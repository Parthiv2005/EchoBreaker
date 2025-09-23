# EchoBreaker

docker-compose up -d --build

docker-compose logs -f worker


docker-compose exec worker python -c "from bias_aware_backend.app.tasks import run_news_gathering; run_news_gathering()"




