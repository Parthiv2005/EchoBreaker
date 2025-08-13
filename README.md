# EchoBreaker
docker run -d -p 6379:6379 redis

# Activate your environment first
source myenv/bin/activate
celery -A bias_aware_backend.app.tasks worker --loglevel=info --concurrency=1

# Activate your environment first
source myenv/bin/activate
python3 -m bias_aware_backend.app.main


