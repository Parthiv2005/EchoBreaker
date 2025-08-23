# bias_aware_backend/app/main.py

# --- DEPENDENCIES: Ensure all are installed ---
# pip install requests beautifulsoup4 sentence-transformers pymongo flask flask-cors feedparser numpy transformers torch gevent gevent-websocket redis apscheduler

from flask import Flask, jsonify, request
from pymongo import MongoClient
from bson import ObjectId
from datetime import datetime, timezone
from apscheduler.schedulers.background import BackgroundScheduler
from flask_socketio import SocketIO
from flask_cors import CORS
import redis
import os

# --- MODIFICATION: Import tasks and config directly ---
from bias_aware_backend.app.feeds_config import NEWS_FEEDS
from bias_aware_backend.app.tasks import start_news_pipeline


# --- Create the Flask App and apply CORS ONCE ---
app = Flask(__name__)
CORS(app)
# --- FIX: Use 'gevent' for async mode, which is compatible with pymongo ---
socketio = SocketIO(app, cors_allowed_origins="*", async_mode="gevent")


# --- Database Setup ---
MONGO_URI = os.getenv("MONGO_URI", "mongodb://mongo:27017/")
client = MongoClient(MONGO_URI)
db = client["bias_aware_news"]
articles_collection = db["articles"]
stories_collection = db["stories"]
articles_collection.create_index("link", unique=True)
articles_collection.create_index("fetched_at")
articles_collection.create_index("story_id")


# --- Real-time Redis Listener ---
def redis_listener():
    """Listens to Redis and emits WebSocket events for new stories."""
    r = redis.Redis(host='localhost', port=6379, db=0)
    pubsub = r.pubsub(ignore_subscribe_messages=True)
    pubsub.subscribe('story_updates')
    print("Redis listener started...")
    for message in pubsub.listen():
        story_id_str = message['data'].decode('utf-8')
        print(f"Received update for story_id: {story_id_str}")

        story_id = ObjectId(story_id_str)
        pipeline = [
            {"$match": {"story_id": story_id}},
            {"$group": {
                "_id": "$story_id", "main_headline": {"$first": "$title"},
                "latest_published_date": {"$first": "$published"}, "article_count": {"$sum": 1},
                "sources": {"$addToSet": {"name": "$source", "bias": "$bias"}},
                "categories": {"$addToSet": "$category"}, "thumbnail": {"$first": "$thumbnail"}
            }},
        ]

        story_data = list(articles_collection.aggregate(pipeline))

        if story_data:
            story = story_data[0]
            story['_id'] = str(story['_id'])
            if not story.get('thumbnail'):
                story['thumbnail'] = f"https://placehold.co/144x144/2D3748/FFFFFF?text={story['sources'][0]['name']}"

            socketio.emit('new_story', story)
            print(f"Emitted 'new_story' event for story_id: {story_id_str}")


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
        {"$sort": {"latest_published_date": -1}}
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
    scheduler = BackgroundScheduler()
    scheduler.add_job(func=start_news_pipeline.delay, trigger="interval", minutes=15)
    scheduler.start()

    socketio.start_background_task(target=redis_listener)

    print("Triggering initial news fetch on startup...")
    start_news_pipeline.delay()

    print("Starting Flask app with SocketIO (gevent)...")
    socketio.run(app, host="0.0.0.0", port=5000, use_reloader=False)
