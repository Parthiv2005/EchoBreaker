# --- Set multiprocessing start method for CUDA compatibility ---
# This must be at the very top of the script
import multiprocessing
if multiprocessing.get_start_method(allow_none=True) != 'spawn':
    multiprocessing.set_start_method('spawn', force=True)

import asyncio
import aiohttp
import re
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
# DO NOT import torch or spacy here. They must be imported inside the worker process.
from lxml import etree as ET
from collections import Counter

# --- Import configurations ---
from bias_aware_backend.app.feeds_config import NEWS_FEEDS
from bias_aware_backend.app.sitemap_config import SITEMAP_SEEDS

# --- Celery Configuration ---
CELERY_BROKER_URL = os.getenv('CELERY_BROKER_URL', 'redis://redis:6379/0')
CELERY_RESULT_BACKEND = os.getenv('CELERY_RESULT_BACKEND', 'redis://redis:6379/0')
celery = Celery('tasks', broker=CELERY_BROKER_URL, backend=CELERY_RESULT_BACKEND)

# --- NEW: Bias Lexicon ---
BIAS_LEXICON = {
    "framing": ["critics say", "experts claim", "according to sources", "sparked outrage", "raised concerns", "some have argued", "it is believed that"],
    "emotional": ["shocking", "horrific", "miracle", "devastating", "heartbreaking", "outrageous", "alarming"],
    "attribution": ["reportedly", "allegedly", "so-called", "unconfirmed reports"],
    "adjectives": ["controversial", "radical", "extremist", "heroic", "brave", "dangerous", "reckless", "bold", "drastic"]
}

# --- New, Data-Driven Comparison Prompt ---
COMPARISON_PROMPT_TEMPLATE = """
You are a senior media analyst synthesizing a structured bias report.
Based *only* on the data provided below, write a single, insightful paragraph explaining how the linguistic framing differs between the perspectives.
The Bias Divergence Score (0=identical, 1=completely different) was {divergence_score:.2f}.

--- DATA FOR {bias_a_name} PERSPECTIVE ---
Unique Biased Phrases Used: {unique_a}

--- DATA FOR {bias_b_name} PERSPECTIVE ---
Unique Biased Phrases Used: {unique_b}

--- SHARED BIAS-INDICATING PHRASES ---
Shared Phrases: {shared}

--- FINAL ANALYSIS ---
"""

# --- Global variables for preloaded models ---
CLUSTER_MODEL = None
SUMMARIZER = None
COMPARISON_MODEL = None
NLP_PROCESSOR = None

@worker_process_init.connect
def preload_models(**kwargs):
    """
    Signal handler to preload AI and NLP models when a worker starts.
    """
    global CLUSTER_MODEL, SUMMARIZER, COMPARISON_MODEL, NLP_PROCESSOR
    # CRITICAL FIX: Import all GPU-related libraries inside the worker process.
    import torch
    import spacy
    from sentence_transformers import SentenceTransformer
    from transformers import pipeline

    cache_dir = "/app/models"
    device = 0 if torch.cuda.is_available() else -1
    print("Preloading AI and NLP models...")
    CLUSTER_MODEL = SentenceTransformer('all-MiniLM-L6-v2', cache_folder=cache_dir)
    SUMMARIZER = pipeline("summarization", model="sshleifer/distilbart-cnn-12-6", model_kwargs={"cache_dir": cache_dir}, device=device)
    COMPARISON_MODEL = pipeline("text2text-generation", model="google/flan-t5-base", model_kwargs={"cache_dir": cache_dir}, device=device)

    try:
        NLP_PROCESSOR = spacy.load('en_core_web_sm')
        print("SpaCy NLP processor loaded.")
    except OSError:
        print("!!! SpaCy model 'en_core_web_sm' not found. Please run 'python -m spacy download en_core_web_sm' before starting.")
        NLP_PROCESSOR = None

    print("--- Worker process ready with preloaded models ---")

# --- Database & NLP Helpers ---
def get_db_connections():
    MONGO_URI = os.getenv("MONGO_URI")
    MONGO_LOCAL_URI = os.getenv("MONGO_LOCAL_URI")
    if not MONGO_URI or not MONGO_LOCAL_URI:
        raise ValueError("Both MONGO_URI and MONGO_LOCAL_URI must be set.")
    online_client = MongoClient(MONGO_URI)
    local_client = MongoClient(MONGO_LOCAL_URI)
    return local_client["bias_aware_news_local"], online_client["bias_aware_news"]

def analyze_text_for_bias_markers(text, lexicon):
    """Uses NLP to extract a set of bias-indicating phrases from text."""
    if not NLP_PROCESSOR or not text:
        return set()

    doc = NLP_PROCESSOR(text.lower())
    found_markers = set()

    for category, phrases in lexicon.items():
        for phrase in phrases:
            if phrase in text.lower():
                found_markers.add(phrase)

    adjectives = {token.lemma_ for token in doc if token.pos_ == 'ADJ' and token.is_stop is False}
    found_markers.update(adjectives.intersection(lexicon.get("adjectives", [])))

    return found_markers

def compare_bias_markers(markers_a, markers_b):
    """Computes comparison metrics between two sets of bias markers."""
    shared_terms = markers_a.intersection(markers_b)
    unique_a = markers_a.difference(markers_b)
    unique_b = markers_b.difference(markers_a)

    total_unique_count = len(unique_a) + len(unique_b)
    total_terms = total_unique_count + len(shared_terms)

    divergence_score = total_unique_count / total_terms if total_terms > 0 else 0.0

    return {
        "unique_a": sorted(list(unique_a)),
        "unique_b": sorted(list(unique_b)),
        "shared": sorted(list(shared_terms)),
        "divergence_score": divergence_score
    }

# --- Asynchronous Scraping & Parsing (Unchanged) ---
async def scrape_article_content(session, url):
    try:
        headers = {'User-Agent': 'Mozilla/5.0'}
        async with session.get(url, headers=headers, timeout=20) as response:
            response.raise_for_status()
            html = await response.text()
            soup = BeautifulSoup(html, 'lxml')
            possible_containers = [soup.find('article'), soup.find('main'), soup.find('div', class_=lambda c: c and any(kw in c for kw in ['article', 'story', 'post-body']))]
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
    og_image = soup.find('meta', property='og:image')
    if og_image and og_image.get('content'): return urljoin(url, og_image['content'])
    twitter_image = soup.find('meta', attrs={'name': 'twitter:image'})
    if twitter_image and twitter_image.get('content'): return urljoin(url, twitter_image['content'])
    img = soup.find('article').find('img') if soup.find('article') else soup.find('img')
    if img and img.get('src'): return urljoin(url, img['src'])
    return None

async def parse_feed_async(session, semaphore, source, bias_value, category, rss_url, local_articles_collection):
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

# --- Celery Task Definitions (Unchanged) ---
@celery.task
def run_news_gathering():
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
                scraped_results = await asyncio.gather(*(scrape_article_content(session, link) for link in new_links))
                link_to_seed_meta = {link: seed for seed in SITEMAP_SEEDS for link in new_links if seed.get('url_pattern', '') in link}
                for i, link in enumerate(new_links):
                    title, full_text, thumbnail = scraped_results[i]
                    if full_text and link in link_to_seed_meta:
                        meta = link_to_seed_meta[link]
                        sitemap_articles.append({"title": title, "link": link, "full_text": full_text, "thumbnail": thumbnail, "source": meta['source'], "category": meta['category'], "bias": meta['bias'], "fetched_at": datetime.now(timezone.utc)})
            rss_articles = [article for feed_result in await asyncio.gather(*feed_tasks) for article in feed_result]
            return rss_articles + sitemap_articles
    new_articles = asyncio.run(main())
    if not new_articles: return print("--- Pipeline finished: No new articles found. ---")
    print(f"--- Found {len(new_articles)} total new articles. Passing to clustering task. ---")
    process_and_cluster_articles.delay(new_articles)

@celery.task
def process_and_cluster_articles(new_articles):
    if not CLUSTER_MODEL: return print("Clustering model not loaded. Aborting.")
    local_db, _ = get_db_connections()
    local_articles_collection = local_db["articles"]
    from sentence_transformers import util
    print(f"Clustering {len(new_articles)} articles in LOCAL DB...")
    texts_to_encode = [f"{a['title']}. {a.get('summary', '') or a.get('full_text', '')[:200]}" for a in new_articles]
    new_embeddings = CLUSTER_MODEL.encode(texts_to_encode, show_progress_bar=True)
    for i, article in enumerate(new_articles): article['title_embedding'] = new_embeddings[i].tolist()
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
            else: unmatched_indices.append(i)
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

# --- RE-ENGINEERED FINAL TASK with NLP ---
@celery.task
def generate_story_summary(story_id_strs):
    """
    Final task. Generates robust summaries, detailed NLP analysis, and insightful comparisons.
    """
    if not all([SUMMARIZER, COMPARISON_MODEL, NLP_PROCESSOR]):
        return print("AI/NLP models not loaded. Aborting summary generation.")

    local_db, online_db = get_db_connections()
    redis_client = redis.Redis(host='redis', port=6379, db=0)
    story_ids = [ObjectId(sid) for sid in story_id_strs]

    print(f"Processing {len(story_ids)} stories with deep NLP analysis...")
    articles_for_sync = list(local_db.articles.find({"story_id": {"$in": story_ids}}))
    if not articles_for_sync:
        return print("No articles found for given story IDs.")

    story_texts = {}
    for article in articles_for_sync:
        story_id = article.get('story_id')
        if not story_id: continue
        if story_id not in story_texts: story_texts[story_id] = {"left": [], "center": [], "right": []}
        bias_raw = article.get('bias', 'center')
        bias_group = "left" if "left" in bias_raw else "right" if "right" in bias_raw else "center"
        story_texts[story_id][bias_group].append(article.get('full_text') or article.get('summary', ''))

    story_summaries = {sid: {} for sid in story_ids}
    story_keywords = {sid: "" for sid in story_ids}
    story_bias_analysis = {sid: {} for sid in story_ids}
    story_comparisons = {sid: "" for sid in story_ids}

    try:
        # Step 1: Keyword Extraction
        keyword_prompts = [{'prompt': f"Extract the 5 most important keywords from this text, separated by commas: {' '.join(text for texts in groups.values() for text in texts)[:4000]}", 'story_id': story_id} for story_id, groups in story_texts.items() if any(groups.values())]
        if keyword_prompts:
            print("Generating keywords...")
            keyword_results = COMPARISON_MODEL([p['prompt'] for p in keyword_prompts], max_length=64, num_beams=4, truncation=True)
            for prompt_data, result in zip(keyword_prompts, keyword_results):
                story_keywords[prompt_data['story_id']] = result['generated_text']

        # Step 2: Summarization
        summarization_batch = [{'text': " ".join(texts), 'story_id': story_id, 'bias': bias} for story_id, groups in story_texts.items() for bias, texts in groups.items() if texts]
        if summarization_batch:
            print("Generating perspective summaries...")
            summary_results = SUMMARIZER([item['text'] for item in summarization_batch], max_length=150, min_length=40, do_sample=False, truncation=True)
            for item, result in zip(summarization_batch, summary_results):
                story_summaries[item['story_id']][item['bias']] = result['summary_text']

        # Step 3: Deep NLP Analysis on full text
        print("Performing deep NLP analysis on full article text...")
        for story_id, groups in story_texts.items():
            for bias, texts in groups.items():
                if texts:
                    full_text = " ".join(texts)
                    markers = analyze_text_for_bias_markers(full_text, BIAS_LEXICON)
                    story_bias_analysis[story_id][bias] = {"markers": markers}

        # Step 4: Final, Data-Driven Comparison
        comparison_prompts = []
        for story_id, analyses in story_bias_analysis.items():
            perspectives = list(analyses.keys())
            if len(perspectives) > 1:
                bias_a = "left" if "left" in perspectives else perspectives[0]
                bias_b = "right" if "right" in perspectives else perspectives[1]

                markers_a = analyses[bias_a]["markers"]
                markers_b = analyses[bias_b]["markers"]

                comparison_data = compare_bias_markers(markers_a, markers_b)

                prompt = COMPARISON_PROMPT_TEMPLATE.format(
                    bias_a_name=bias_a.upper(),
                    bias_b_name=bias_b.upper(),
                    keywords=story_keywords.get(story_id, "this news event"),
                    divergence_score=comparison_data["divergence_score"],
                    unique_a=", ".join(comparison_data["unique_a"]) or "None",
                    unique_b=", ".join(comparison_data["unique_b"]) or "None",
                    shared=", ".join(comparison_data["shared"]) or "None"
                )
                comparison_prompts.append({'prompt': prompt, 'story_id': story_id})
                story_bias_analysis[story_id]['comparison_details'] = comparison_data

        if comparison_prompts:
            print(f"Generating final comparisons for {len(comparison_prompts)} stories...")
            comparison_results = COMPARISON_MODEL([p['prompt'] for p in comparison_prompts], max_length=300, min_length=75, no_repeat_ngram_size=2, early_stopping=True, truncation=True)
            for prompt_data, result in zip(comparison_prompts, comparison_results):
                story_comparisons[prompt_data['story_id']] = result['generated_text'].replace("FINAL ANALYSIS:", "").strip()

    except Exception as e:
        print(f"### AI/NLP model inference failed: {e}")

    # --- Write to ONLINE DB ---
    print(f"Pushing processed data to ONLINE DB...")
    story_ops = []
    for story_id in story_ids:
        summaries = story_summaries.get(story_id, {})
        comparison = story_comparisons.get(story_id)
        final_comparison = comparison or ("Not enough perspectives to generate a comparison." if len(summaries) > 1 else next(iter(summaries.values()), "Analysis pending."))

        update_data = {
            'summaries': summaries,
            'bias_analysis': story_bias_analysis.get(story_id, {}),
            'keywords': story_keywords.get(story_id, ""),
            'comparison': final_comparison,
            'last_updated': datetime.now(timezone.utc)
        }
        if 'bias_analysis' in update_data and update_data['bias_analysis']:
            for bias, data in update_data['bias_analysis'].items():
                if 'markers' in data: data['markers'] = sorted(list(data['markers']))

        story_ops.append(UpdateOne({"_id": story_id}, {"$set": update_data}, upsert=True))

    article_ops = [UpdateOne({"link": art["link"]}, {"$set": art}, upsert=True) for art in articles_for_sync]

    if story_ops:
        online_db.stories.bulk_write(story_ops, ordered=False)
        print(f"  -> Upserted {len(story_ops)} stories to ONLINE DB.")
    if article_ops:
        online_db.articles.bulk_write(article_ops, ordered=False)
        print(f"  -> Upserted {len(article_ops)} associated articles to ONLINE DB.")

    # --- Publish Notifications ---
    if story_ops:
        print(f"  -> Publishing {len(story_ops)} story updates to Redis.")
        for op in story_ops:
            redis_client.publish('story_updates', str(op._filter['_id']))

