from flask import Blueprint, request
from bias_aware_backend.app.feeds_config import NEWS_FEEDS
from bias_aware_backend.app.parser import parse_feed
from bias_aware_backend.app.services.bias_middleware import apply_bias

news_bp = Blueprint("news", __name__)

@news_bp.route("/api/news", methods=["GET"])
@apply_bias("news")  # If you still want bias middleware applied
def get_news():
    source = request.args.get("source", "news18").lower()
    category = request.args.get("category", "india").lower()

    if source not in NEWS_FEEDS:
        return {"error": "Invalid source"}, 400

    source_info = NEWS_FEEDS[source]
    feed_url = source_info["feeds"].get(category)

    if not feed_url:
        return {"error": "Invalid category"}, 400

    articles = parse_feed(feed_url)

    # Pass along bias info for frontend visualization
    return {
        "source": source,
        "bias": source_info["bias"],
        "articles": articles,
        "article_count": len(articles)
    }
