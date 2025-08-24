# EchoBreaker
docker-compose up -d --build
\\
docker-compose exec worker python -c "from bias_aware_backend.app.tasks import start_news_pipeline; start_news_pipeline()"
\\
docker-compose logs -f worker
\\
sudo lsof -i :27017


