# bias_aware_backend/app/main.py

from flask import Flask, jsonify, request
from pymongo import MongoClient
from bson import ObjectId
from bson.errors import InvalidId
from datetime import datetime, timezone
from flask_socketio import SocketIO
from flask_cors import CORS
import redis
import os

# Create the Flask App and apply CORS
app = Flask(__name__)
CORS(app)
# Use gevent for async mode
socketio = SocketIO(app, cors_allowed_origins="*", async_mode="gevent")

# --- Database Setup ---
MONGO_URI = os.getenv("MONGO_URI", "mongodb://mongo:27017/")
client = MongoClient(MONGO_URI)
db = client["bias_aware_news"]
articles_collection = db["articles"]
stories_collection = db["stories"]

# Create indexes on startup for faster queries
articles_collection.create_index("link", unique=True)
articles_collection.create_index("fetched_at")
articles_collection.create_index("story_id")


def redis_listener():
    """Listens to Redis and emits WebSocket events for new stories."""
    r = redis.Redis(host='redis', port=6379, db=0)
    pubsub = r.pubsub(ignore_subscribe_messages=True)
    pubsub.subscribe('story_updates')
    print("Redis listener started...")

    for message in pubsub.listen():
        story_id_str = message['data'].decode('utf-8')
        print(f"Received update for story_id: {story_id_str}")

        try:
            story_id = ObjectId(story_id_str)
            pipeline = [
                {"$match": {"story_id": story_id}},
                {"$group": {
                    "_id": "$story_id",
                    "main_headline": {"$first": "$title"},
                    "latest_published_date": {"$max": "$fetched_at"},
                    "article_count": {"$sum": 1},
                    "sources": {"$addToSet": {"name": "$source", "bias": "$bias"}},
                    "categories": {"$addToSet": "$category"},
                    "thumbnail": {"$first": "$thumbnail"}
                }},
            ]
            story_data = list(articles_collection.aggregate(pipeline))

            if story_data:
                story = story_data[0]
                if len(story.get('sources', [])) >= 2:
                    story['_id'] = str(story['_id'])
                    if not story.get('thumbnail'):
                        source_name = story['sources'][0]['name'] if story.get('sources') else 'News'
                        story['thumbnail'] = f"https://placehold.co/144x144/2D3748/FFFFFF?text={source_name}"

                    socketio.emit('new_story', story)
                    print(f"Emitted 'new_story' event for story_id: {story_id_str}")
        except Exception as e:
            print(f"Error processing story update for {story_id_str}: {e}")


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
            {"$limit": 100}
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
    try:
        obj_id = ObjectId(story_id)
        articles = list(articles_collection.find({"story_id": obj_id}, {'title_embedding': 0}))
        for article in articles:
            article['_id'] = str(article['_id'])
            article['story_id'] = str(article['story_id'])
        return jsonify(articles)
    except InvalidId:
        return jsonify({"error": "Invalid story ID format"}), 400
    except Exception as e:
        return jsonify({"error": "An error occurred", "details": str(e)}), 500

@app.route("/api/story/<story_id>/summary", methods=["GET"])
def get_story_summary(story_id):
    try:
        obj_id = ObjectId(story_id)
        summary_data = stories_collection.find_one({"_id": obj_id})
        if summary_data:
            summary_data['_id'] = str(summary_data['_id'])
            return jsonify(summary_data)
        else:
            return jsonify({"error": "Summary not found for this story. It might still be generating."}), 404
    except InvalidId:
        return jsonify({"error": "Invalid story ID format"}), 400
    except Exception as e:
        return jsonify({"error": "An error occurred", "details": str(e)}), 500


# Start the Redis listener in the background
socketio.start_background_task(target=redis_listener)

# --- Cloud Run entry point ---
if __name__ == "__main__":
    # Use PORT environment variable provided by Cloud Run, default 8080 for local testing
    port = int(os.environ.get("PORT", 8080))
    print(f"Starting app on 0.0.0.0:{port}")
    socketio.run(app, host="0.0.0.0", port=port, debug=True, allow_unsafe_werkzeug=True)

