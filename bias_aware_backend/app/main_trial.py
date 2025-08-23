# bias_aware_backend/app/main.py

# --- DEPENDENCIES: Ensure all are installed ---
# pip install requests beautifulsoup4 sentence-transformers pymongo flask flask-cors feedparser numpy transformers torch

from concurrent.futures import ThreadPoolExecutor, as_completed
from pymongo import MongoClient, UpdateOne
from flask import Flask, jsonify, request
import feedparser
from datetime import datetime, timezone, timedelta
import numpy as np
import json
import math
from flask_cors import CORS
import requests
from bs4 import BeautifulSoup
from urllib.parse import urljoin
from transformers import pipeline

from sentence_transformers import SentenceTransformer, util
from bson import ObjectId

from bias_aware_backend.app import create_app
# --- MODIFICATION: Import the new centralized config ---
from bias_aware_backend.app.feeds_config import NEWS_FEEDS
import os


# --- Create the Flask App and apply CORS ONCE ---
app = create_app()
CORS(app)

# --- Load the NLP models once on startup ---
print("Loading sentence-transformer model for clustering...")
CLUSTER_MODEL = SentenceTransformer('all-MiniLM-L6-v2')
print("Clustering model loaded.")

print("Loading summarization model locally... (This may take a while on first run)")
SUMMARIZER = pipeline("summarization", model="sshleifer/distilbart-cnn-12-6")
print("Summarization model loaded.")

# --- NEW: Load a separate model for text generation/comparison ---
print("Loading text generation model for comparison...")
COMPARER = pipeline("text2text-generation", model="t5-small")
print("Comparison model loaded.")


# --- Database Setup ---
MONGO_URI = os.getenv("MONGO_URI", "mongodb://localhost:27017/")
client = MongoClient(MONGO_URI)
db = client["bias_aware_news"]
articles_collection = db["articles"]
stories_collection = db["stories"]
articles_collection.create_index("link", unique=True)
articles_collection.create_index("fetched_at")
articles_collection.create_index("story_id")


# --- MODIFIED: Smarter Web Scraping Function ---
def scrape_article_text(url):
    """
    Scrapes the main text content from a given article URL, trying to avoid
    footers and boilerplate text.
    """
    try:
        headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'}
        response = requests.get(url, headers=headers, timeout=10)
        response.raise_for_status()
        soup = BeautifulSoup(response.content, 'html.parser')

        main_content = soup.find('article') or soup.find('main') or soup.find(id='main-content') or soup.find(class_='main-content') or soup

        paragraphs = main_content.find_all('p')

        end_phrases = ['read more', 'about the author', 'for the latest news', 'download the', 'follow us on']

        content = []
        for p in paragraphs:
            text = p.get_text().lower()
            if any(phrase in text for phrase in end_phrases):
                break
            content.append(p.get_text())

        full_text = ' '.join(content)

        if len(full_text) < 200:
            return ""

        return full_text
    except requests.RequestException as e:
        print(f"    -> Could not scrape text from {url}: {e}")
        return ""

def scrape_thumbnail(url, soup):
    og_image = soup.find('meta', property='og:image')
    if og_image and og_image.get('content'):
        return og_image['content']
    twitter_image = soup.find('meta', attrs={'name': 'twitter:image'})
    if twitter_image and twitter_image.get('content'):
        return twitter_image['content']
    img = soup.find('img')
    if img and img.get('src'):
        return urljoin(url, img['src'])
    return None

def parse_feed(source, bias_value, category, rss_url):
    print(f"Attempting to fetch: {source} - {category}...")
    try:
        feed = feedparser.parse(rss_url)
        if feed.bozo:
            raise Exception(f"Feed is malformed. Reason: {feed.bozo_exception}")
        if not feed.entries:
            return []

        start_of_yesterday = (datetime.now(timezone.utc) - timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)

        recent_entries = []
        for entry in feed.entries:
            published_dt = None
            if hasattr(entry, "published_parsed") and entry.published_parsed:
                try:
                    published_dt = datetime(*entry.published_parsed[:6], tzinfo=timezone.utc)
                except (ValueError, TypeError): continue
            if published_dt and published_dt >= start_of_yesterday:
                recent_entries.append(entry)

        if not recent_entries: return []

        recent_links = [entry.get("link") for entry in recent_entries if entry.get("link")]
        existing_links = {doc['link'] for doc in articles_collection.find({"link": {"$in": recent_links}}, {"link": 1})}
        print(f"  -> Feed has {len(recent_entries)} recent articles. {len(existing_links)} are already in DB.")

        parsed_articles = []
        for entry in recent_entries:
            link = entry.get("link")
            if link and link not in existing_links:
                print(f"  -> Scraping NEW recent article: {link}")
                full_text = scrape_article_text(link)
                thumbnail_url = None
                try:
                    headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'}
                    response = requests.get(link, headers=headers, timeout=10)
                    soup = BeautifulSoup(response.content, 'html.parser')
                    thumbnail_url = scrape_thumbnail(link, soup)
                except requests.RequestException: pass

                parsed_articles.append({
                    "title": entry.get("title", ""), "link": link, "published": entry.get("published", ""),
                    "summary": entry.get("summary", ""), "full_text": full_text, "thumbnail": thumbnail_url,
                    "source": source, "category": category, "bias": bias_value,
                    "fetched_at": datetime.now(timezone.utc)
                })

        if parsed_articles:
            print(f"--> SUCCESS: Scraped {len(parsed_articles)} new articles for {source} - {category}.")
        return parsed_articles
    except Exception as e:
        print(f"### FAILED to process feed {source} - {category}: {e}\n")
        return []

def fetch_all_articles():
    feed_tasks = []
    # --- MODIFICATION: Iterate through the new centralized config ---
    for source, source_data in NEWS_FEEDS.items():
        bias = source_data['bias']
        for category, url in source_data['feeds'].items():
            feed_tasks.append((source, bias, category, url))

    articles = []
    with ThreadPoolExecutor(max_workers=10) as executor:
        futures = [executor.submit(parse_feed, *args) for args in feed_tasks]
        for future in as_completed(futures):
            articles.extend(future.result())
    return articles

def fetch_and_store_all_news():
    new_articles = fetch_all_articles()
    if not new_articles:
        print("No new articles fetched.")
        return

    print(f"Fetched {len(new_articles)} new articles. Now clustering...")

    texts_to_encode = [f"{a['title']}. {a.get('summary', '')}" for a in new_articles]
    new_embeddings = CLUSTER_MODEL.encode(texts_to_encode, show_progress_bar=True)

    for i, article in enumerate(new_articles):
        article['title_embedding'] = new_embeddings[i]

    two_days_ago = datetime.now(timezone.utc) - timedelta(days=2)
    recent_articles_from_db = list(articles_collection.find(
        {"fetched_at": {"$gte": two_days_ago}, "title_embedding": {"$exists": True}},
        {"_id": 0, "story_id": 1, "title_embedding": 1}
    ))

    articles_to_write = []
    unmatched_articles = new_articles
    updated_story_ids = set()

    if recent_articles_from_db:
        db_story_ids = [a['story_id'] for a in recent_articles_from_db]
        db_embeddings = np.array([a['title_embedding'] for a in recent_articles_from_db], dtype=np.float32)
        print("Calculating similarity for new articles against database...")
        cosine_scores = util.cos_sim(new_embeddings, db_embeddings)
        unmatched_articles = []
        for i, article in enumerate(new_articles):
            best_match_index = cosine_scores[i].argmax()
            if cosine_scores[i][best_match_index] > 0.85:
                story_id = db_story_ids[best_match_index]
                article['story_id'] = story_id
                articles_to_write.append(article)
                updated_story_ids.add(story_id)
            else:
                unmatched_articles.append(article)
        print(f"{len(unmatched_articles)} articles did not match. Clustering them now...")

    if unmatched_articles:
        unmatched_embeddings = np.array([a['title_embedding'] for a in unmatched_articles])
        cosine_scores = util.cos_sim(unmatched_embeddings, unmatched_embeddings)
        story_id_map = {}
        for i, article in enumerate(unmatched_articles):
            if i in story_id_map:
                story_id = story_id_map[i]
                article['story_id'] = story_id
            else:
                new_story_id = ObjectId()
                article['story_id'] = new_story_id
                story_id = new_story_id
                for j in range(i + 1, len(unmatched_articles)):
                    if cosine_scores[i][j] > 0.85:
                        story_id_map[j] = new_story_id
            articles_to_write.append(article)
            updated_story_ids.add(story_id)

    if articles_to_write:
        operations = [UpdateOne({"link": a["link"]}, {"$set": {**a, 'title_embedding': a['title_embedding'].tolist()}}, upsert=True) for a in articles_to_write]
        print(f"Preparing to write {len(operations)} articles to the database...")
        articles_collection.bulk_write(operations, ordered=False)
        print("Database write complete.")

    if updated_story_ids:
        print(f"Found {len(updated_story_ids)} new or updated stories. Generating summaries...")
        generate_summaries_in_batch(list(updated_story_ids))

def generate_summaries_in_batch(story_ids):
    for story_id in story_ids:
        articles = list(articles_collection.find({"story_id": story_id}))
        if not articles: continue

        bias_groups = {"left": [], "center": [], "right": []}
        for article in articles:
            text = article.get('full_text') if len(article.get('full_text', '')) > 100 else article.get('summary', '')
            if "left" in article.get('bias', ''): bias_groups["left"].append(text)
            elif "right" in article.get('bias', ''): bias_groups["right"].append(text)
            else: bias_groups["center"].append(text)

        texts_to_summarize = [" ".join(texts) for bias, texts in bias_groups.items() if texts]
        biases_to_process = [bias for bias, texts in bias_groups.items() if texts]

        if not texts_to_summarize: continue

        # --- NEW: Improved, structured prompt for summarization ---
        prompts = [
            f"Summarize the following news text from a {bias} perspective. Focus on the key facts and present them as a bulleted list:"
            f"\n\n{text}"
            for bias, text in zip(biases_to_process, texts_to_summarize)
        ]

        generated_summaries = SUMMARIZER(prompts, max_length=150, min_length=40, do_sample=False, truncation=True)
        summaries = {biases_to_process[i]: s['summary_text'] for i, s in enumerate(generated_summaries)}

        comparison = generate_comparison_locally(summaries)

        stories_collection.update_one(
            {"_id": story_id},
            {"$set": {"summaries": summaries, "comparison": comparison, "last_updated": datetime.now(timezone.utc)}},
            upsert=True
        )
        print(f"  -> Saved summary for story_id: {story_id}")

# --- MODIFIED: Use the new COMPARER model with a better prompt ---
def generate_comparison_locally(summaries):
    prompt = "You are a neutral, fact-focused news analyst. Below are summaries of the same news event from multiple political perspectives. Compare them objectively, noting differences in focus, tone, and key facts or omissions. Present your analysis concisely and without expressing personal opinions or favoring any perspective. Structure your answer as: Focus differences – how each version frames the story. Tone differences – emotional or rhetorical style used. Factual differences – facts emphasized, downplayed, or missing.\n\n"
    if summaries.get('left'): prompt += f"Left Perspective Summary: {summaries['left']}\n\n"
    if summaries.get('center'): prompt += f"Center Perspective Summary: {summaries['center']}\n\n"
    if summaries.get('right'): prompt += f"Right Perspective Summary: {summaries['right']}\n\n"
    prompt += "Comparative Analysis:"
    try:
        if len(summaries) < 2: return "Not enough different perspectives to generate a comparison."

        # Use the text-generation model for this task
        comparison = COMPARER(prompt, max_length=200, min_length=50, do_sample=False, truncation=True)
        return comparison[0]['generated_text']
    except Exception as e:
        print(f"Error during local comparison generation: {e}")
        return "Could not generate bias comparison."

# --- API Endpoints ---
@app.route("/api/stories", methods=["GET"])
def get_stories():
    today_utc = datetime.now(timezone.utc)
    start_of_day = today_utc.replace(hour=0, minute=0, second=0, microsecond=0)
    pipeline = [
        {"$match": {"$expr": {"$gte": [{"$dateFromString": {"dateString": "$published", "onError": datetime.fromtimestamp(0, tz=timezone.utc)}}, start_of_day]}}},
        {"$sort": {"published": -1}},
        {"$group": {
            "_id": "$story_id", "main_headline": {"$first": "$title"},
            "latest_published_date": {"$first": "$published"}, "article_count": {"$sum": 1},
            "sources": {"$addToSet": {"name": "$source", "bias": "$bias"}},
            "categories": {"$addToSet": "$category"}, "thumbnail": {"$first": "$thumbnail"}
        }},
        {"$match": {"$expr": {"$gte": [{"$size": "$sources"}, 2]}}},
        {"$addFields": {
            "bias_diversity_score": {"$size": {"$setUnion": ["$sources.bias"]}},
            "recency_score": {
                "$divide": [
                    {"$subtract": [datetime.now(timezone.utc), {"$dateFromString": {"dateString": "$latest_published_date", "onError": datetime.now(timezone.utc)}}]},
                    3600000
                ]
            }
        }},
        {"$addFields": {
            "importance_score": {
                "$add": [
                    {"$multiply": ["$article_count", 10]},
                    {"$multiply": ["$bias_diversity_score", 20]},
                    {"$divide": [100, {"$add": [1, "$recency_score"]}]}
                ]
            }
        }},
        {"$sort": {"importance_score": -1}}
    ]
    stories = list(articles_collection.aggregate(pipeline))
    for story in stories:
        story['_id'] = str(story['_id'])
        if not story.get('thumbnail'):
            story['thumbnail'] = f"https://placehold.co/144x144/2D3748/FFFFFF?text={story['sources'][0]['name']}"
    return jsonify({"stories": stories})

@app.route("/api/story/<story_id>", methods=["GET"])
def get_story_details(story_id):
    try:
        articles = list(articles_collection.find({"story_id": ObjectId(story_id)}, {'title_embedding': 0}))
        for article in articles:
            article['_id'] = str(article['_id'])
            article['story_id'] = str(article['story_id'])
        return jsonify(articles)
    except Exception as e:
        return jsonify({"error": "Invalid story ID format", "details": str(e)}), 400

@app.route("/api/story/<story_id>/summary", methods=["GET"])
def get_story_summary(story_id):
    try:
        summary_data = stories_collection.find_one({"_id": ObjectId(story_id)})
        if summary_data:
            summary_data['_id'] = str(summary_data['_id'])
            return jsonify(summary_data)
        else:
            return jsonify({"error": "Summary not found for this story. It might still be generating."}), 404
    except Exception as e:
        return jsonify({"error": "An error occurred", "details": str(e)}), 500

if __name__ == "__main__":
    app.config["DB"] = db
    app.config["ARTICLES_COLLECTION"] = articles_collection
    print("Fetching news on startup...")
    fetch_and_store_all_news()
    app.run(debug=True, host="0.0.0.0", port=5000)
