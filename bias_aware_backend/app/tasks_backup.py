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

# --- Import all configurations ---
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


# --- Helper to get a fresh DB connection ---
def get_db_connection():
    MONGO_URI = os.getenv("MONGO_URI")
    client = MongoClient(MONGO_URI)
    return client["bias_aware_news"]

# --- Asynchronous Scraping & Parsing ---
async def scrape_article_content(session, url):
    try:
        headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'}
        async with session.get(url, headers=headers, timeout=30) as response:
            response.raise_for_status()
            html = await response.text()

            try:
                soup = BeautifulSoup(html, 'lxml')
            except Exception:
                soup = BeautifulSoup(html, 'html.parser')

            possible_containers = [
                soup.find('article'), soup.find('main'),
                soup.find('div', class_=lambda x: x and 'article' in x),
                soup.find('div', class_=lambda x: x and 'story' in x),
                soup.find('div', id=lambda x: x and 'content' in x)
            ]
            main_content = next((container for container in possible_containers if container), soup)

            end_phrases = [
                'read more', 'about the author', 'for the latest news', 'subscribe to our newsletter',
                'follow us on', 'related stories', 'also read', 'click here to', 'advertisement'
            ]
            paragraphs = main_content.find_all('p')
            content = [p.get_text(strip=True) for p in paragraphs if p.get_text(strip=True) and len(p.get_text(strip=True).split()) > 10 and not any(phrase in p.get_text(strip=True).lower() for phrase in end_phrases)]

            full_text = ' '.join(content)
            thumbnail = scrape_thumbnail(url, soup)
            title = soup.find('h1').get_text(strip=True) if soup.find('h1') else "No Title Found"

            return title, full_text if len(full_text) > 200 else "", thumbnail
    except Exception as e:
        print(f"    -> Could not scrape {url}: {e}")
        return None, "", None

def scrape_thumbnail(url, soup):
    og_image = soup.find('meta', property='og:image')
    if og_image and og_image.get('content'):
        return urljoin(url, og_image['content'])
    twitter_image = soup.find('meta', attrs={'name': 'twitter:image'})
    if twitter_image and twitter_image.get('content'):
        return urljoin(url, twitter_image['content'])
    main_content = soup.find('article') or soup.find('main')
    if main_content:
        img = main_content.find('img')
        if img and img.get('src'):
            return urljoin(url, img['src'])
    return None

async def parse_feed_async(session, semaphore, source, bias_value, category, rss_url, articles_collection):
    async with semaphore:
        print(f"Fetching feed: {source} - {category}...")
        try:
            async with session.get(rss_url, timeout=30, allow_redirects=True) as response:
                feed_text = await response.text()
                feed = feedparser.parse(feed_text)
                if feed.bozo: return {'type': 'rss', 'data': []}
                two_days_ago = (datetime.now(timezone.utc) - timedelta(days=2)).replace(hour=0, minute=0, second=0, microsecond=0)
                recent_entries = [
                    entry for entry in feed.entries
                    if hasattr(entry, "published_parsed") and
                       entry.published_parsed and
                       datetime(*entry.published_parsed[:6], tzinfo=timezone.utc) >= two_days_ago
                ]
                if not recent_entries: return {'type': 'rss', 'data': []}
                recent_links = [entry.get("link") for entry in recent_entries if entry.get("link")]
                existing_links = {doc['link'] for doc in articles_collection.find({"link": {"$in": recent_links}}, {"link": 1})}
                articles_to_scrape = [entry for entry in recent_entries if entry.get("link") and entry.link not in existing_links]

                parsed_articles = []
                for entry in articles_to_scrape:
                    _, full_text, thumbnail = await scrape_article_content(session, entry.link)
                    if full_text:
                        parsed_articles.append({
                            "title": entry.get("title", ""), "link": entry.link, "published": entry.get("published", ""),
                            "summary": entry.get("summary", ""), "full_text": full_text, "thumbnail": thumbnail,
                            "source": source, "category": category, "bias": bias_value,
                            "fetched_at": datetime.now(timezone.utc)
                        })
                print(f"--> SUCCESS: Scraped {len(parsed_articles)} new articles for {source} - {category}.")
                return {'type': 'rss', 'data': parsed_articles}
        except Exception as e:
            print(f"### FAILED to process feed {source} - {category}: ErrorType={type(e).__name__}, Message='{e}'\n")
            return {'type': 'rss', 'data': []}

async def parse_sitemap_recursive(session, semaphore, url, all_links):
    async with semaphore:
        try:
            async with session.get(url, timeout=30, allow_redirects=True) as response:
                xml_content = await response.text()
                root = ET.fromstring(xml_content)
                namespaces = {'ns': 'http://www.sitemaps.org/schemas/sitemap/0.9'}
                if 'sitemapindex' in root.tag:
                    sitemaps = root.findall('.//ns:sitemap', namespaces) or root.findall('.//{http://www.sitemaps.org/schemas/sitemap/0.9}sitemap')
                    sitemap_urls = [s.find('ns:loc', namespaces).text for s in sitemaps if s.find('ns:loc', namespaces) is not None]
                    await asyncio.gather(*(parse_sitemap_recursive(session, semaphore, s_url, all_links) for s_url in sitemap_urls))
                else:
                    urls = root.findall('.//ns:loc', namespaces) or root.findall('.//{http://www.sitemaps.org/schemas/sitemap/0.9}loc')
                    for u in urls:
                        if u.text:
                            all_links.add(u.text)
        except Exception as e:
            print(f"### FAILED to parse sitemap/index at {url}: {e}")

# --- Celery Task Definitions ---
@celery.task
def run_news_gathering():
    """Single entry point to run both RSS and Sitemap parsers concurrently."""
    print("--- Starting Combined News Gathering Task ---")

    db = get_db_connection()
    articles_collection = db["articles"]

    async def main():
        semaphore = asyncio.Semaphore(20)
        async with aiohttp.ClientSession() as session:
            feed_tasks = [
                parse_feed_async(session, semaphore, source, data['bias'], category, url, articles_collection)
                for source, data in NEWS_FEEDS.items()
                for category, url in data['feeds'].items()
            ]

            async def process_sitemap_seed(seed):
                sitemap_articles = []
                print(f"Processing sitemap for source: {seed['source']}")

                all_links_from_seed = set()
                await parse_sitemap_recursive(session, semaphore, seed['url'], all_links_from_seed)
                print(f"  -> Found {len(all_links_from_seed)} total links in sitemap.")

                if not all_links_from_seed: return {'type': 'sitemap', 'data': []}

                existing_links = {doc['link'] for doc in articles_collection.find({"link": {"$in": list(all_links_from_seed)}}, {"link": 1})}
                new_links = all_links_from_seed - existing_links
                print(f"  -> Found {len(new_links)} new articles to process.")

                scrape_tasks = [scrape_article_content(session, link) for link in new_links]
                scraped_results = await asyncio.gather(*scrape_tasks)

                for i, link in enumerate(new_links):
                    title, full_text, thumbnail = scraped_results[i]
                    if full_text:
                        sitemap_articles.append({
                            "title": title, "link": link, "published": "", "summary": "",
                            "full_text": full_text, "thumbnail": thumbnail,
                            "source": seed['source'], "category": seed['category'], "bias": seed['bias'],
                            "fetched_at": datetime.now(timezone.utc)
                        })
                return {'type': 'sitemap', 'data': sitemap_articles}

            sitemap_tasks = [process_sitemap_seed(seed) for seed in SITEMAP_SEEDS]

            results = await asyncio.gather(*feed_tasks, *sitemap_tasks, return_exceptions=True)

            all_new_articles = []
            rss_count = 0
            sitemap_count = 0

            for res in results:
                if isinstance(res, dict) and 'type' in res:
                    if res['type'] == 'rss':
                        rss_count += len(res['data'])
                    elif res['type'] == 'sitemap':
                        sitemap_count += len(res['data'])
                    all_new_articles.extend(res['data'])

            print(f"--- RSS Feeds found {rss_count} new articles. ---")
            print(f"--- Sitemaps found {sitemap_count} new articles. ---")

            return all_new_articles

    new_articles = asyncio.run(main())

    if not new_articles:
        print("--- Combined Pipeline finished: No new articles found. ---")
        return

    print(f"--- Combined Pipeline found {len(new_articles)} total new articles. Processing... ---")
    process_and_cluster_articles.delay(new_articles)


@celery.task
def process_and_cluster_articles(new_articles):
    db = get_db_connection()
    articles_collection = db["articles"]

    from sentence_transformers import util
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
            if cosine_scores[i][best_match_index] > 0.75:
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
                    if cosine_scores[i][j] > 0.775:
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
    db = get_db_connection()
    articles_collection = db["articles"]
    stories_collection = db["stories"]
    redis_client = redis.Redis(host='redis', port=6379, db=0)

    summarizer = SUMMARIZER
    comparison_generator = COMPARISON_MODEL

    print(f"Generating summaries for a batch of {len(story_id_strs)} stories...")

    all_texts_to_summarize = []
    story_map = []
    bias_groups_map = {}

    for story_id_str in story_id_strs:
        story_id = ObjectId(story_id_str)
        articles = list(articles_collection.find({"story_id": story_id}))
        if not articles:
            continue

        bias_groups_map[story_id] = {"left": [], "center": [], "right": []}
        for article in articles:
            text = article.get('full_text') or article.get('summary', '')
            bias = article.get('bias', 'center')
            if "left" in bias: bias_groups_map[story_id]["left"].append(text)
            elif "right" in bias: bias_groups_map[story_id]["right"].append(text)
            else: bias_groups_map[story_id]["center"].append(text)

        for bias, texts in bias_groups_map[story_id].items():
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

    comparison_prompts = []
    comparison_story_ids = []
    for story_id, bias_groups in bias_groups_map.items():
        perspectives = {bias: " ".join(texts) for bias, texts in bias_groups.items() if texts}
        if len(perspectives) > 1:
            prompt = (
                "You are a sophisticated AI media analyst. Your task is to perform a comparative analysis of the following news reports, which cover the same event from different political perspectives. "
                "Your goal is to help the reader understand how different media outlets shape a narrative through their reporting. "
                "Focus exclusively on the DIFFERENCES in language, framing, and details. Do NOT provide a general summary of the event itself.\n\n"
                "you MUST pick out the keywords in the articles and display it."
            )
            for bias, text in perspectives.items():
                prompt += f"--- {bias.upper()} PERSPECTIVE ---\n{text[:1500]}\n\n"
            prompt += "ANALYSIS OF DIFFERENCES:"

            comparison_prompts.append(prompt)
            comparison_story_ids.append(story_id)

    if comparison_prompts:
        print(f"Generating {len(comparison_prompts)} bias comparisons with advanced model...")
        try:
            comparison_results = comparison_generator(
                comparison_prompts,
                max_length=256,
                min_length=50,
                no_repeat_ngram_size=2,
                num_beams=4,
                early_stopping=True
            )
            for i, result in enumerate(comparison_results):
                story_id = comparison_story_ids[i]
                comparison_text = result['generated_text'].replace("ANALYSIS OF DIFFERENCES:", "").strip()
                bulk_updates[story_id]['comparison'] = comparison_text
        except Exception as e:
            print(f"Comparison generator failed: {e}")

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

