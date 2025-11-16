from flask import Flask
from bias_aware_backend.app.routes.news import news_bp

def create_app():
    app = Flask(__name__)

    # Register the single dynamic news route
    app.register_blueprint(news_bp)

    return app
