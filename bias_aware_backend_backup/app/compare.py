import os
from pymongo import MongoClient
from bson import ObjectId
from collections import Counter
import re
import spacy
import numpy as np
from textblob import TextBlob
from datetime import datetime, timezone

# --- Configuration ---
# This script is designed to connect to a LOCAL MongoDB instance.
# It uses "MONGO_LOCAL_URI" if set, otherwise defaults to "localhost:27017".
MONGO_URI = os.getenv("MONGO_LOCAL_URI") or "mongodb://localhost:27017"
DB_NAME = "bias_aware_news_local"

# Try to load the spacy model. If it fails, provide a helpful error.
try:
    nlp = spacy.load("en_core_web_sm")
except IOError:
    print("Spacy model 'en_core_web_sm' not found.")
    print("Please run: python -m spacy download en_core_web_sm")
    exit(1)


BIAS_LEXICON = {
    "framing": ["critics say", "experts claim", "according to sources", "sparked outrage", "raised concerns"],
    "emotional": ["shocking", "horrific", "miracle", "devastating", "heartbreaking", "outrageous"],
    "adjectives": ["controversial", "radical", "extremist", "heroic", "brave", "dangerous", "reckless", "bold", "drastic"],
}

# --- Utility Functions ---

def clean_text(text):
    text = re.sub(r"\s+", " ", text)
    return text.strip()

def extract_linguistic_features(text):
    """Extract adjectives, named entities, sentiment, and bias markers."""
    doc = nlp(text)
    adjectives = [token.lemma_ for token in doc if token.pos_ == "ADJ"]
    entities = [ent.label_ for ent in doc.ents]
    sentiment = TextBlob(text).sentiment.polarity

    markers = set()
    for category, phrases in BIAS_LEXICON.items():
        for phrase in phrases:
            if phrase in text.lower():
                markers.add(phrase)

    return {
        "adjectives": adjectives,
        "entities": entities,
        "sentiment": sentiment,
        "markers": markers
    }

def compare_groups(features):
    """Compare linguistic features between bias groups."""
    comparisons = {}
    groups = list(features.keys())
    for i in range(len(groups)):
        for j in range(i + 1, len(groups)):
            g1, g2 = groups[i], groups[j]
            a1, a2 = Counter(features[g1]["adjectives"]), Counter(features[g2]["adjectives"])
            shared_adj = set(a1.keys()) & set(a2.keys())
            unique_1 = set(a1.keys()) - set(a2.keys())
            unique_2 = set(a2.keys()) - set(a1.keys())

            sentiment_diff = round(features[g1]["sentiment"] - features[g2]["sentiment"], 3)
            marker_overlap = len(features[g1]["markers"].intersection(features[g2]["markers"]))
            marker_divergence = len(features[g1]["markers"].symmetric_difference(features[g2]["markers"]))

            comparisons[f"{g1}_vs_{g2}"] = {
                "shared_adjectives": list(shared_adj)[:10],
                "unique_to_" + g1: list(unique_1)[:10],
                "unique_to_" + g2: list(unique_2)[:10],
                "sentiment_difference": sentiment_diff,
                "shared_bias_markers": marker_overlap,
                "divergent_bias_markers": marker_divergence,
            }
    return comparisons

def summarize_comparison(story_title, comp):
    """Generate a simple natural summary of comparison stats."""
    text_lines = [f"📰 **{story_title}**"]
    for pair, data in comp.items():
        t = (
            f"🔸 {pair.replace('_vs_', ' vs ')}:\n"
            f"    - Shared adjectives: {', '.join(data['shared_adjectives']) or 'None'}\n"
            f"    - Sentiment difference: {data['sentiment_difference']}\n"
            f"    - Shared bias markers: {data['shared_bias_markers']}, Divergent markers: {data['divergent_bias_markers']}\n"
        )
        text_lines.append(t)
    return "\n".join(text_lines)


# --- MAIN ---
if __name__ == "__main__":
    try:
        client = MongoClient(MONGO_URI)
        # Ping the server to check the connection
        client.admin.command('ping')
        db = client[DB_NAME]
    except Exception as e:
        print(f"Failed to connect to MongoDB at {MONGO_URI}.")
        print("Please ensure a local MongoDB server is running.")
        print(f"Error: {e}")
        exit(1)

    stories = list(db["stories"].find().sort("last_updated", -1).limit(3))

    if not stories:
        print(f"No stories found in the '{DB_NAME}' database.")
        print("Ensure your local worker has run and populated the database.")
        exit()

    print(f"🧾 Analyzing top {len(stories)} stories from '{DB_NAME}'...\n")

    for story in stories:
        story_id = story["_id"]
        # Try to find a meaningful title from the summaries
        title = story.get("summaries", {}).get("center") or \
                story.get("summaries", {}).get("left") or \
                story.get("summaries", {}).get("right") or \
                "Untitled Story"

        articles = list(db["articles"].find({"story_id": story_id}))

        grouped = {"left": [], "center": [], "right": []}
        for art in articles:
            text = art.get("full_text") or art.get("summary", "")
            if "left" in art.get("bias", ""):
                grouped["left"].append(clean_text(text))
            elif "right" in art.get("bias", ""):
                grouped["right"].append(clean_text(text))
            else:
                grouped["center"].append(clean_text(text))

        # Extract linguistic features per group
        features = {}
        for bias, texts in grouped.items():
            if texts:
                combined = " ".join(texts)
                features[bias] = extract_linguistic_features(combined)

        if len(features) < 2:
            print(f"⚠️  Story '{title}' lacks multiple bias perspectives. Skipping.\n")
            continue

        # Compare features between groups
        comparison = compare_groups(features)

        # Print summary
        print(summarize_comparison(title, comparison))
        print("-" * 80)
