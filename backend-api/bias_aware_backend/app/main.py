# bias_aware_backend/app/main.py

from flask import Flask, jsonify
from pymongo import MongoClient
from bson import ObjectId
from bson.errors import InvalidId
from flask_cors import CORS
import os

# --- Flask app setup ---
app = Flask(__name__)
CORS(app)

# --- MongoDB Atlas setup ---
MONGO_URI = os.getenv("MONGO_URI", "mongodb://localhost:27017/")
client = MongoClient(MONGO_URI)
db = client["bias_aware_news"]
articles_collection = db["articles"]
stories_collection = db["stories"]

# Create indexes on startup for faster queries
articles_collection.create_index("link", unique=True)
articles_collection.create_index("fetched_at")
articles_collection.create_index("story_id")


# --- API Endpoints ---
@app.route("/api/stories", methods=["GET"])
def get_stories():
    try:
        pipeline = [
            {"$sort": {"fetched_at": -1}},
            {"$group": {
                "_id": "$story_id",
                "main_headline": {"$first": "$title"},
                "latest_published_date": {"$max": "$fetched_at"},
                "article_count": {"$sum": 1},
                "sources": {"$addToSet": "$source"},
                "source_details": {"$addToSet": {"name": "$source", "bias": "$bias"}},
                "categories": {"$addToSet": "$category"},
                "thumbnail": {"$first": "$thumbnail"}
            }},
            {"$match": {"$expr": {"$gte": [{"$size": "$sources"}, 2]}}},
            {"$sort": {"latest_published_date": -1}},
            #{"$limit": 100}
        ]
        stories = list(articles_collection.aggregate(pipeline))
        for story in stories:
            story['_id'] = str(story['_id'])
            if not story.get('thumbnail'):
                source_name = story['source_details'][0]['name'] if story.get('source_details') else 'News'
                story['thumbnail'] = f"https://placehold.co/144x144/2D3748/FFFFFF?text={source_name}"
            story['sources'] = story.pop('source_details')
        return jsonify({"stories": stories})
    except Exception as e:
        return jsonify({"error": "An error occurred fetching stories", "details": str(e)}), 500


@app.route("/api/story/<story_id>", methods=["GET"])
def get_story_details(story_id):
    """
    --- EDIT: This is now a unified endpoint ---
    It fetches both the articles and the AI-generated summary/comparison for a story.
    """
    try:
        obj_id = ObjectId(story_id)

        # 1. Fetch all articles for the story
        articles = list(articles_collection.find({"story_id": obj_id}, {'title_embedding': 0}))
        for article in articles:
            article['_id'] = str(article['_id'])
            article['story_id'] = str(article['story_id'])

        # 2. Fetch the AI-generated summary data
        summary_data = stories_collection.find_one({"_id": obj_id})
        if summary_data:
            summary_data['_id'] = str(summary_data['_id'])
        else:
            # Provide a default structure if the summary is still being generated
            summary_data = {
                "_id": story_id,
                "summaries": {},
                "comparison": "AI analysis is currently being generated for this story. Please check back in a few moments.",
            }

        # 3. Combine into a single, efficient response
        response_data = {
            "articles": articles,
            "summary": summary_data
        }

        return jsonify(response_data)

    except InvalidId:
        return jsonify({"error": "Invalid story ID format"}), 400
    except Exception as e:
        return jsonify({"error": "An error occurred", "details": str(e)}), 500


# --- Cloud Run entry point ---
if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8080))
    print(f"Starting API on 0.0.0.0:{port}")
    app.run(host="0.0.0.0", port=port)

