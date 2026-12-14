# The store as a container: what QA tools build and test for each pull request.
# No env vars needed: demo mode and the test-setup API are on, and the dummy data is loaded at start.
# Port 8000, health check GET /health. The app needs no internet access.
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    DEMO_MODE=1 \
    SEED_API=1 \
    DJANGO_DEBUG=0 \
    DJANGO_ALLOWED_HOSTS=* \
    DB_PATH=/app/data/db.sqlite3

WORKDIR /app
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY . ./
RUN useradd --create-home --uid 10001 app && mkdir -p /app/data && chown -R app /app
USER app

EXPOSE 8000
CMD ["sh", "-c", "python manage.py migrate --noinput && python manage.py seed_demo && exec python manage.py runserver 0.0.0.0:8000 --noreload"]
