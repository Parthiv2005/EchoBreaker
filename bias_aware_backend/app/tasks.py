# bias_aware_backend/app/tasks.py

# --- EDIT: Added multiprocessing fix for CUDA ---
import multiprocessing
# Set the start method to 'spawn' to be compatible with CUDA in forked processes
# This must be done at the very top of the script
if multiprocessing.get_start_method(allow_none=True) != 'spawn':
    multiprocessing.set_start_method('spawn', force=True)

import asyncio
import aiohttp
from celery import Celery
from celery.signals import worker_process_init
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


# --- EDIT: Preload models when worker starts instead of lazy loading ---
CLUSTER_MODEL = None
SUMMARIZER = None

@worker_process_init.connect
def preload_models(**kwargs):
    """
    Signal handler to preload AI models when a Celery worker process starts.
    This ensures models are loaded into memory once, upfront, for consistent performance.
    """
    global CLUSTER_MODEL, SUMMARIZER
    from sentence_transformers import SentenceTransformer
    from transformers import pipeline

    print("Preloading AI models for worker process...")

    # Load the clustering model
    CLUSTER_MODEL = SentenceTransformer('all-MiniLM-L6-v2')
    print("Clustering model loaded.")

    # Load the summarization model, using GPU if available
    device = 0 if torch.cuda.is_available() else -1
    SUMMARIZER = pipeline("summarization", model="sshleifer/distilbart-cnn-12-6", device=device)
    print("Summarization model loaded.")

    print("--- Worker process ready with preloaded models ---")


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
        return "", None

def scrape_thumbnail(url, soup):
    og_image = soup.find('meta', property='og:image')
    if og_image and og_image.get('content'):
        return og_image['content']
    twitter_image = soup.find('meta', attrs={'name': 'twitter:image'})
    if twitter_image and twitter_image.get('content'):
        return twitter_image['content']
    main_content = soup.find('article') or soup.find('main')
    if main_content:
        img = main_content.find('img')
        if img and img.get('src'):
            return urljoin(url, img['src'])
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
    # --- EDIT: Directly use the preloaded model ---
    model = CLUSTER_MODEL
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
        story_ids_str_list = [str(sid) for sid in updated_story_ids]
        generate_story_summary.delay(story_ids_str_list)

@celery.task
def generate_story_summary(story_id_strs):
    # --- EDIT: Directly use the preloaded model ---
    summarizer = SUMMARIZER
    print(f"Generating summaries for a batch of {len(story_id_strs)} stories...")

    all_texts_to_summarize = []
    story_map = []
    comparison_map = {}

    for story_id_str in story_id_strs:
        story_id = ObjectId(story_id_str)
        articles = list(articles_collection.find({"story_id": story_id}))
        if not articles:
            continue

        comparison_map[story_id] = {}
        bias_groups = {"left": [], "center": [], "right": []}
        for article in articles:
            text = article.get('full_text') or article.get('summary', '')
            if "left" in article.get('bias', ''): bias_groups["left"].append(text)
            elif "right" in article.get('bias', ''): bias_groups["right"].append(text)
            else: bias_groups["center"].append(text)

        for bias, texts in bias_groups.items():
            if texts:
                all_texts_to_summarize.append(" ".join(texts))
                story_map.append({'story_id': story_id, 'bias': bias})

    if not all_texts_to_summarize:
        print("No text found to summarize in this batch.")
        return

    print(f"Summarizing {len(all_texts_to_summarize)} text blocks...")
    generated_summaries = summarizer(all_texts_to_summarize, max_length=150, min_length=40, do_sample=False, truncation=True)

    bulk_updates = {}
    for i, result in enumerate(generated_summaries):
        story_info = story_map[i]
        story_id = story_info['story_id']
        bias = story_info['bias']
        summary_text = result['summary_text']

        if story_id not in bulk_updates:
            bulk_updates[story_id] = {'summaries': {}}

        bulk_updates[story_id]['summaries'][bias] = summary_text
        comparison_map[story_id][bias] = summary_text

    comparison_texts = []
    comparison_story_ids = []
    for story_id, summaries in comparison_map.items():
        if len(summaries) > 1:
            prompt = "Compare and contrast the following summaries from different political perspectives:\n\n"
            for bias, summary in summaries.items():
                prompt += f"--- {bias.upper()} PERSPECTIVE ---\n{summary}\n\n"
            comparison_texts.append(prompt)
            comparison_story_ids.append(story_id)

    if comparison_texts:
        print(f"Generating {len(comparison_texts)} bias comparisons...")
        comparison_results = summarizer(comparison_texts, max_length=200, min_length=50, do_sample=False, truncation=True)
        for i, result in enumerate(comparison_results):
            story_id = comparison_story_ids[i]
            bulk_updates[story_id]['comparison'] = result['summary_text']

    for story_id, data in bulk_updates.items():
        stories_collection.update_one(
            {"_id": story_id},
            {"$set": {
                "summaries": data.get('summaries', {}),
                "comparison": data.get('comparison', "Not enough perspectives to generate a comparison."),
                "last_updated": datetime.now(timezone.utc)
            }},
            upsert=True
        )
        story_id_str = str(story_id)
        print(f"  -> Saved summary for story_id: {story_id_str}")
        redis_client.publish('story_updates', story_id_str)
        print(f"  -> Published update for story_id: {story_id_str}")
