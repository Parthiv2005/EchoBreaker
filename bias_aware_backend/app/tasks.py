# bias_aware_backend/app/tasks.py

# --- Set multiprocessing start method for CUDA compatibility ---
# This must be at the very top of the script
import multiprocessing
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
import xml.etree.ElementTree as ET

# --- Import configurations ---
from bias_aware_backend.app.feeds_config import NEWS_FEEDS
from bias_aware_backend.app.sitemap_config import SITEMAP_SEEDS

# --- Celery Configuration ---
CELERY_BROKER_URL = os.getenv('CELERY_BROKER_URL', 'redis://redis:6379/0')
CELERY_RESULT_BACKEND = os.getenv('CELERY_RESULT_BACKEND', 'redis://redis:6379/0')
celery = Celery('tasks', broker=CELERY_BROKER_URL, backend=CELERY_RESULT_BACKEND)

# --- Global variables for preloaded models ---
CLUSTER_MODEL = None
SUMMARIZER = None
COMPARISON_MODEL = None

@worker_process_init.connect
def preload_models(**kwargs):
    """
    Signal handler to preload AI models from the local cache when a
    Celery worker process starts.
    """
    global CLUSTER_MODEL, SUMMARIZER, COMPARISON_MODEL
    from sentence_transformers import SentenceTransformer
    from transformers import pipeline

    cache_dir = "/app/models"
    device = 0 if torch.cuda.is_available() else -1
    print("Preloading AI models from local cache...")

    print(f"--> [1/3] Loading clustering model from {cache_dir}...")
    CLUSTER_MODEL = SentenceTransformer('all-MiniLM-L6-v2', cache_folder=cache_dir)
    print("--> [1/3] Clustering model loaded.")

    print(f"--> [2/3] Loading summarization model from {cache_dir}...")
    SUMMARIZER = pipeline("summarization", model="sshleifer/distilbart-cnn-12-6", model_kwargs={"cache_dir": cache_dir}, device=device)
    print("--> [2/3] Summarization model loaded.")

    print(f"--> [3/3] Loading comparison model from {cache_dir}...")
    COMPARISON_MODEL = pipeline("text2text-generation", model="google/flan-t5-base", model_kwargs={"cache_dir": cache_dir}, device=device)
    print("--> [3/3] Comparison model loaded.")

    print("--- Worker process ready with preloaded models ---")

# --- Database Connection Helper ---
def get_db_connections():
    """
    Establishes connections to both the local staging and online production MongoDB databases.
    Returns a tuple of (local_db, online_db).
    """
    MONGO_URI = os.getenv("MONGO_URI")
    MONGO_LOCAL_URI = os.getenv("MONGO_LOCAL_URI")

    if not MONGO_URI or not MONGO_LOCAL_URI:
        raise ValueError("Both MONGO_URI (online) and MONGO_LOCAL_URI (local staging) environment variables must be set.")

    online_client = MongoClient(MONGO_URI)
    local_client = MongoClient(MONGO_LOCAL_URI)

    return local_client["bias_aware_news_local"], online_client["bias_aware_news"]

# --- Asynchronous Scraping & Parsing (No changes needed here) ---
async def scrape_article_content(session, url):
    """Scrapes the title, full text content, and thumbnail image from a given article URL."""
    try:
        headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'}
        async with session.get(url, headers=headers, timeout=20) as response:
            response.raise_for_status()
            html = await response.text()
            soup = BeautifulSoup(html, 'lxml')
            possible_containers = [
                soup.find('article'), soup.find('main'),
                soup.find('div', class_=lambda c: c and any(kw in c for kw in ['article', 'story', 'post-body']))
            ]
            main_content = next((c for c in possible_containers if c), soup)
            end_phrases = ['read more', 'about the author', 'subscribe', 'follow us', 'related stories']
            paragraphs = [p.get_text(strip=True) for p in main_content.find_all('p') if p.get_text(strip=True) and len(p.get_text(strip=True).split()) > 10 and not any(phrase in p.get_text(strip=True).lower() for phrase in end_phrases)]
            full_text = ' '.join(paragraphs)
            thumbnail = scrape_thumbnail(url, soup)
            title = soup.find('h1').get_text(strip=True) if soup.find('h1') else "No Title Found"
            return title, full_text if len(full_text) > 200 else "", thumbnail
    except Exception as e:
        print(f"    -> Could not scrape {url}: {type(e).__name__} - {e}")
        return None, "", None

def scrape_thumbnail(url, soup):
    """Extracts a thumbnail URL from HTML soup."""
    og_image = soup.find('meta', property='og:image')
    if og_image and og_image.get('content'):
        return urljoin(url, og_image['content'])
    twitter_image = soup.find('meta', attrs={'name': 'twitter:image'})
    if twitter_image and twitter_image.get('content'):
        return urljoin(url, twitter_image['content'])
    img = soup.find('article').find('img') if soup.find('article') else soup.find('img')
    if img and img.get('src'):
        return urljoin(url, img['src'])
    return None

async def parse_feed_async(session, semaphore, source, bias_value, category, rss_url, local_articles_collection):
    """Parses a single RSS feed, scraping only new articles not already in the local DB."""
    async with semaphore:
        print(f"Fetching feed: {source} - {category}...")
        try:
            async with session.get(rss_url, timeout=20) as response:
                feed = feedparser.parse(await response.text())
                if feed.bozo: return []
                two_days_ago = datetime.now(timezone.utc) - timedelta(days=2)
                recent_entries = [e for e in feed.entries if hasattr(e, "published_parsed") and e.published_parsed and datetime(*e.published_parsed[:6], tzinfo=timezone.utc) >= two_days_ago and e.get("link")]
                if not recent_entries: return []
                existing_links = {doc['link'] for doc in local_articles_collection.find({"link": {"$in": [e.link for e in recent_entries]}}, {"link": 1})}
                articles_to_scrape = [e for e in recent_entries if e.link not in existing_links]
                parsed_articles = []
                for entry in articles_to_scrape:
                    _, full_text, thumbnail = await scrape_article_content(session, entry.link)
                    if full_text:
                        parsed_articles.append({"title": entry.get("title", ""), "link": entry.link, "published": entry.get("published", ""), "summary": entry.get("summary", ""), "full_text": full_text, "thumbnail": thumbnail, "source": source, "category": category, "bias": bias_value, "fetched_at": datetime.now(timezone.utc)})
                print(f"--> SUCCESS: Scraped {len(parsed_articles)} new articles for {source} - {category}.")
                return parsed_articles
        except Exception as e:
            print(f"### FAILED to process feed {source} - {category}: {type(e).__name__} - {e}")
            return []

async def parse_sitemap_recursive(session, semaphore, url, discovered_links_set):
    """Recursively parses sitemaps to find all article URLs."""
    async with semaphore:
        try:
            async with session.get(url, timeout=20) as response:
                root = ET.fromstring(await response.text())
                sitemaps = root.findall('.//{*}sitemap/{*}loc')
                urls = root.findall('.//{*}url/{*}loc')
                if sitemaps:
                    await asyncio.gather(*(parse_sitemap_recursive(session, semaphore, loc.text, discovered_links_set) for loc in sitemaps if loc.text))
                elif urls:
                    for loc in urls:
                        if loc.text: discovered_links_set.add(loc.text)
        except Exception as e:
            print(f"### FAILED to parse sitemap at {url}: {type(e).__name__} - {e}")

# --- Celery Task Definitions ---

@celery.task
def run_news_gathering():
    """
    Entry point task. Gathers news from all sources and saves raw articles
    to the LOCAL staging database.
    """
    print("--- Starting News Gathering Task (Writing to LOCAL DB) ---")
    local_db, _ = get_db_connections()
    local_articles_collection = local_db["articles"]

    async def main():
        semaphore = asyncio.Semaphore(20)
        async with aiohttp.ClientSession() as session:
            feed_tasks = [parse_feed_async(session, semaphore, source, data['bias'], category, url, local_articles_collection) for source, data in NEWS_FEEDS.items() for category, url in data['feeds'].items()]
            all_sitemap_links = set()
            await asyncio.gather(*(parse_sitemap_recursive(session, semaphore, seed['url'], all_sitemap_links) for seed in SITEMAP_SEEDS))

            sitemap_articles = []
            if all_sitemap_links:
                existing_links = {doc['link'] for doc in local_articles_collection.find({"link": {"$in": list(all_sitemap_links)}}, {"link": 1})}
                new_links = all_sitemap_links - existing_links
                print(f"--- Sitemaps: Found {len(new_links)} new articles to process.")
                scraped_results = await asyncio.gather(*(scrape_article_content(session, link) for link in new_links))
                link_to_seed_meta = {link: seed for seed in SITEMAP_SEEDS for link in new_links if seed.get('url_pattern', '') in link}
                for i, link in enumerate(new_links):
                    title, full_text, thumbnail = scraped_results[i]
                    if full_text and link in link_to_seed_meta:
                        meta = link_to_seed_meta[link]
                        sitemap_articles.append({"title": title, "link": link, "full_text": full_text, "thumbnail": thumbnail, "source": meta['source'], "category": meta['category'], "bias": meta['bias'], "fetched_at": datetime.now(timezone.utc)})

            rss_articles = [article for feed_result in await asyncio.gather(*feed_tasks) for article in feed_result]
            print(f"--- RSS Feeds found {len(rss_articles)} new articles. ---")
            print(f"--- Sitemaps found {len(sitemap_articles)} new articles. ---")
            return rss_articles + sitemap_articles

    new_articles = asyncio.run(main())
    if not new_articles:
        print("--- Pipeline finished: No new articles found. ---")
        return

    print(f"--- Found {len(new_articles)} total new articles. Passing to clustering task. ---")
    process_and_cluster_articles.delay(new_articles)

@celery.task
def process_and_cluster_articles(new_articles):
    """
    Reads new articles, clusters them with recent articles from the LOCAL DB,
    and saves the updated articles (with story_id) back to the LOCAL DB.
    """
    if not CLUSTER_MODEL:
        print("Clustering model not loaded. Aborting.")
        return

    local_db, _ = get_db_connections()
    local_articles_collection = local_db["articles"]
    from sentence_transformers import util

    print(f"Clustering {len(new_articles)} articles in LOCAL DB...")
    texts_to_encode = [f"{a['title']}. {a.get('summary', '') or a.get('full_text', '')[:200]}" for a in new_articles]
    new_embeddings = CLUSTER_MODEL.encode(texts_to_encode, show_progress_bar=True)
    for i, article in enumerate(new_articles):
        article['title_embedding'] = new_embeddings[i].tolist()

    two_days_ago = datetime.now(timezone.utc) - timedelta(days=2)
    recent_articles = list(local_articles_collection.find({"fetched_at": {"$gte": two_days_ago}, "title_embedding": {"$exists": True}}, {"_id": 0, "story_id": 1, "title_embedding": 1}))
    articles_to_write, unmatched_articles, updated_story_ids = [], new_articles, set()

    if recent_articles:
        db_story_ids = [a['story_id'] for a in recent_articles]
        db_embeddings = np.array([a['title_embedding'] for a in recent_articles])
        cosine_scores = util.cos_sim(np.array([a['title_embedding'] for a in new_articles]), db_embeddings)
        unmatched_indices = []
        for i, article in enumerate(new_articles):
            best_match_idx = cosine_scores[i].argmax()
            if cosine_scores[i][best_match_idx] > 0.75:
                story_id = db_story_ids[best_match_idx]
                article['story_id'] = story_id
                articles_to_write.append(article)
                updated_story_ids.add(story_id)
            else:
                unmatched_indices.append(i)
        unmatched_articles = [new_articles[i] for i in unmatched_indices]

    if unmatched_articles:
        unmatched_embeddings = np.array([a['title_embedding'] for a in unmatched_articles])
        cosine_scores = util.cos_sim(unmatched_embeddings, unmatched_embeddings)
        processed = set()
        for i in range(len(unmatched_articles)):
            if i in processed: continue
            new_story_id = ObjectId()
            unmatched_articles[i]['story_id'] = new_story_id
            updated_story_ids.add(new_story_id)
            processed.add(i)
            for j in range(i + 1, len(unmatched_articles)):
                if j not in processed and cosine_scores[i][j] > 0.775:
                    unmatched_articles[j]['story_id'] = new_story_id
                    processed.add(j)
        articles_to_write.extend(unmatched_articles)

    if articles_to_write:
        operations = [UpdateOne({"link": a["link"]}, {"$set": a}, upsert=True) for a in articles_to_write]
        result = local_articles_collection.bulk_write(operations, ordered=False)
        print(f"LOCAL DB write complete: {result.upserted_count} inserted, {result.modified_count} updated.")

    if updated_story_ids:
        generate_story_summary.delay([str(sid) for sid in updated_story_ids])

@celery.task
def generate_story_summary(story_id_strs):
    """
    Final task. Reads stories from LOCAL DB, generates summaries/comparisons,
    and pushes the final, processed stories and their articles to the ONLINE DB.
    """
    if not all([SUMMARIZER, COMPARISON_MODEL]):
        print("AI models not loaded. Aborting summary generation.")
        return

    local_db, online_db = get_db_connections()
    redis_client = redis.Redis(host='redis', port=6379, db=0)
    story_ids = [ObjectId(sid) for sid in story_id_strs]

    # --- Phase 1: Read and Process from LOCAL DB ---
    print(f"Processing {len(story_ids)} stories from LOCAL DB...")
    articles_for_sync = list(local_db.articles.find({"story_id": {"$in": story_ids}}))
    if not articles_for_sync:
        print("No articles found in local DB for given story IDs.")
        return

    story_objects = {sid: {"left": [], "center": [], "right": []} for sid in story_ids}
    for article in articles_for_sync:
        text = article.get('full_text') or article.get('summary', '')
        bias_map = {"left": "left", "right": "right"}
        bias_key = next((v for k, v in bias_map.items() if k in article.get('bias', 'center')), "center")
        story_objects[article['story_id']][bias_key].append(text)

    # --- Phase 2: Run AI Models ---
    summarization_batch = [{'text': " ".join(texts), 'story_id': story_id, 'bias': bias} for story_id, groups in story_objects.items() for bias, texts in groups.items() if texts]
    comparison_prompts = []
    if summarization_batch:
        generated_summaries = SUMMARIZER([item['text'] for item in summarization_batch], max_length=150, min_length=40, do_sample=False, truncation=True)
        for i, result in enumerate(generated_summaries): summarization_batch[i]['summary_text'] = result['summary_text']
        for item in summarization_batch:
            perspectives = {b: " ".join(t) for b, t in story_objects[item['story_id']].items() if t}
            if len(perspectives) > 1 and item['story_id'] not in [p['story_id'] for p in comparison_prompts]:
                prompt = "You are a media analyst... Focus ONLY on the DIFFERENCES... Identify specific keywords...\n\n" + "".join([f"--- {b.upper()} PERSPECTIVE ---\n{t[:1500]}\n\n" for b, t in perspectives.items()]) + "ANALYSIS OF DIFFERENCES:"
                comparison_prompts.append({'prompt': prompt, 'story_id': item['story_id']})

    if comparison_prompts:
        comparison_results = COMPARISON_MODEL([p['prompt'] for p in comparison_prompts], max_length=256, min_length=50, no_repeat_ngram_size=2, num_beams=4, early_stopping=True)
        for i, result in enumerate(comparison_results): comparison_prompts[i]['comparison_text'] = result['generated_text'].replace("ANALYSIS OF DIFFERENCES:", "").strip()

    # --- Phase 3: Write Processed Data to ONLINE DB ---
    print(f"Pushing processed data to ONLINE DB...")
    story_updates, story_id_to_comparison = {}, {p['story_id']: p['comparison_text'] for p in comparison_prompts}
    for item in summarization_batch:
        story_id = item['story_id']
        if story_id not in story_updates: story_updates[story_id] = {'summaries': {}, 'last_updated': datetime.now(timezone.utc), 'comparison': story_id_to_comparison.get(story_id, "Not enough perspectives.")}
        story_updates[story_id]['summaries'][item['bias']] = item['summary_text']

    story_ops = [UpdateOne({"_id": sid}, {"$set": data}, upsert=True) for sid, data in story_updates.items()]
    article_ops = [UpdateOne({"link": art["link"]}, {"$set": art}, upsert=True) for art in articles_for_sync]

    if story_ops:
        online_db.stories.bulk_write(story_ops, ordered=False)
        print(f"  -> Upserted {len(story_ops)} stories to ONLINE DB.")
    if article_ops:
        online_db.articles.bulk_write(article_ops, ordered=False)
        print(f"  -> Upserted {len(article_ops)} associated articles to ONLINE DB.")

    # --- Phase 4: Publish Notifications ---
    if story_ops:
        print(f"  -> Publishing {len(story_ops)} story updates to Redis.")
        for op in story_ops:
            redis_client.publish('story_updates', str(op._filter['_id']))
