# bias_aware_backend/app/tasks.py

import asyncio
import aiohttp
from celery import Celery
from pymongo import MongoClient, UpdateOne
import feedparser
from datetime import datetime, timezone, timedelta
import numpy as np
from bs4 import BeautifulSoup
from urllib.parse import urljoin
from bson import ObjectId
import os
import redis
import torch

# --- GPU CHECK ---
if torch.cuda.is_available():
    print("GPU is available and will be used!")
else:
    print("GPU not found, falling back to CPU.")

from bias_aware_backend.app.feeds_config import NEWS_FEEDS

# --- Celery Configuration ---
CELERY_BROKER_URL = os.getenv('CELERY_BROKER_URL', 'redis://redis:6379/0')
CELERY_RESULT_BACKEND = os.getenv('CELERY_RESULT_BACKEND', 'redis://redis:6379/0')
celery = Celery('tasks', broker=CELERY_BROKER_URL, backend=CELERY_RESULT_BACKEND)

# --- Database & Redis Setup (inside the worker) ---
MONGO_URI = os.getenv("MONGO_URI", "mongodb://mongo:27017/")
client = MongoClient(MONGO_URI)
db = client["bias_aware_news"]
articles_collection = db["articles"]
stories_collection = db["stories"]
redis_client = redis.Redis(host='redis', port=6379, db=0)


# --- Models are loaded inside the tasks (lazy loading) ---
CLUSTER_MODEL = None
SUMMARIZER = None

def get_cluster_model():
    """ Loads the clustering model if it hasn't been loaded yet. """
    global CLUSTER_MODEL
    if CLUSTER_MODEL is None:
        from sentence_transformers import SentenceTransformer
        print("Loading sentence-transformer model for clustering in worker...")
        CLUSTER_MODEL = SentenceTransformer('all-MiniLM-L6-v2')
        print("Clustering model loaded.")
    return CLUSTER_MODEL

def get_summarizer_model():
    """ Loads the summarization model if it hasn't been loaded yet. """
    global SUMMARIZER
    if SUMMARIZER is None:
        from transformers import pipeline
        print("Loading summarization model locally in worker...")
        SUMMARIZER = pipeline("summarization", model="sshleifer/distilbart-cnn-12-6")
        print("Summarization model loaded.")
    return SUMMARIZER

# --- Asynchronous Scraping Functions ---
async def scrape_article_content(session, url):
    try:
        headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'}
        async with session.get(url, headers=headers, timeout=30) as response:
            response.raise_for_status()
            html = await response.text()
            soup = BeautifulSoup(html, 'html.parser')

            main_content = soup.find('article') or soup.find('main') or soup
            paragraphs = main_content.find_all('p')
            end_phrases = ['read more', 'about the author', 'for the latest news']
            content = [p.get_text() for p in paragraphs if not any(phrase in p.get_text().lower() for phrase in end_phrases)]
            full_text = ' '.join(content)

            thumbnail = scrape_thumbnail(url, soup)

            return full_text if len(full_text) > 200 else "", thumbnail
    except Exception as e:
        # This error is expected for sites that block scraping
        # print(f"    -> Could not scrape {url}: {e}")
        return "", None

# --- EDIT: Improved Thumbnail Scraping Logic ---
def scrape_thumbnail(url, soup):
    """
    Scrapes for the best possible thumbnail image.
    1. Prioritizes social media meta tags (og:image, twitter:image) which are most reliable.
    2. Falls back to searching for the first image within the main <article> or <main> tag.
       This is much more accurate than grabbing the first image on the entire page (which is often a logo).
    3. Returns None if no suitable image is found.
    """
    # 1. Prioritize social media meta tags
    og_image = soup.find('meta', property='og:image')
    if og_image and og_image.get('content'):
        return og_image['content']

    twitter_image = soup.find('meta', attrs={'name': 'twitter:image'})
    if twitter_image and twitter_image.get('content'):
        return twitter_image['content']

    # 2. Fallback to searching within the main article content
    main_content = soup.find('article') or soup.find('main')
    if main_content:
        img = main_content.find('img')
        if img and img.get('src'):
            # Construct absolute URL if the src is relative
            return urljoin(url, img['src'])

    # 3. If no image is found in the main content, return None
    return None


async def parse_feed_async(session, source, bias_value, category, rss_url):
    print(f"Fetching feed: {source} - {category}...")
    try:
        async with session.get(rss_url, timeout=30, allow_redirects=True) as response:
            feed_text = await response.text()
            feed = feedparser.parse(feed_text)
            if feed.bozo: return []

            start_of_yesterday = (datetime.now(timezone.utc) - timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)

            recent_entries = [
                entry for entry in feed.entries
                if hasattr(entry, "published_parsed") and
                   entry.published_parsed and
                   datetime(*entry.published_parsed[:6], tzinfo=timezone.utc) >= start_of_yesterday
            ]

            if not recent_entries: return []

            recent_links = [entry.get("link") for entry in recent_entries if entry.get("link")]
            existing_links = {doc['link'] for doc in articles_collection.find({"link": {"$in": recent_links}}, {"link": 1})}

            articles_to_scrape = [entry for entry in recent_entries if entry.get("link") and entry.link not in existing_links]

            scraping_tasks = [scrape_article_content(session, entry.link) for entry in articles_to_scrape]
            scraped_results = await asyncio.gather(*scraping_tasks)

            parsed_articles = []
            for i, entry in enumerate(articles_to_scrape):
                full_text, thumbnail = scraped_results[i]
                parsed_articles.append({
                    "title": entry.get("title", ""), "link": entry.link, "published": entry.get("published", ""),
                    "summary": entry.get("summary", ""), "full_text": full_text, "thumbnail": thumbnail,
                    "source": source, "category": category, "bias": bias_value,
                    "fetched_at": datetime.now(timezone.utc)
                })

            print(f"--> SUCCESS: Scraped {len(parsed_articles)} new articles for {source} - {category}.")
            return parsed_articles
    except Exception as e:
        print(f"### FAILED to process feed {source} - {category}: ErrorType={type(e).__name__}, Message='{e}'\n")
        return []

# --- Celery Task Definitions ---
@celery.task
def start_news_pipeline():
    print("--- Starting News Pipeline ---")

    async def main():
        async with aiohttp.ClientSession() as session:
            feed_tasks = [
                parse_feed_async(session, source, data['bias'], category, url)
                for source, data in NEWS_FEEDS.items()
                for category, url in data['feeds'].items()
            ]
            list_of_article_lists = await asyncio.gather(*feed_tasks)
            return [article for sublist in list_of_article_lists for article in sublist]

    new_articles = asyncio.run(main())

    if not new_articles:
        print("--- Pipeline finished: No new articles found. ---")
        return

    process_and_cluster_articles.delay(new_articles)

@celery.task
def process_and_cluster_articles(new_articles):
    from sentence_transformers import util
    model = get_cluster_model()
    print(f"Clustering {len(new_articles)} new articles...")

    texts_to_encode = [f"{a['title']}. {a.get('summary', '')}" for a in new_articles]
    new_embeddings = model.encode(texts_to_encode, show_progress_bar=True)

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
        articles_collection.bulk_write(operations, ordered=False)
        print(f"Database write complete for {len(operations)} articles.")

    if updated_story_ids:
        for story_id in updated_story_ids:
            generate_story_summary.delay(str(story_id))

@celery.task
def generate_story_summary(story_id_str):
    story_id = ObjectId(story_id_str)
    summarizer = get_summarizer_model()
    print(f"Generating summary for story_id: {story_id}")
    articles = list(articles_collection.find({"story_id": story_id}))
    if not articles: return

    bias_groups = {"left": [], "center": [], "right": []}
    for article in articles:
        text = article.get('full_text') if len(article.get('full_text', '')) > 100 else article.get('summary', '')
        if "left" in article.get('bias', ''): bias_groups["left"].append(text)
        elif "right" in article.get('bias', ''): bias_groups["right"].append(text)
        else: bias_groups["center"].append(text)

    texts_to_summarize = [" ".join(texts) for bias, texts in bias_groups.items() if texts]
    biases_to_process = [bias for bias, texts in bias_groups.items() if texts]

    if not texts_to_summarize: return

    generated_summaries = summarizer(texts_to_summarize, max_length=150, min_length=40, do_sample=False, truncation=True)
    summaries = {biases_to_process[i]: s['summary_text'] for i, s in enumerate(generated_summaries)}

    comparison = "AI comparison would go here."

    stories_collection.update_one(
        {"_id": story_id},
        {"$set": {"summaries": summaries, "comparison": comparison, "last_updated": datetime.now(timezone.utc)}},
        upsert=True
    )
    print(f"  -> Saved summary for story_id: {story_id}")

    redis_client.publish('story_updates', story_id_str)
    print(f"  -> Published update for story_id: {story_id_str}")
