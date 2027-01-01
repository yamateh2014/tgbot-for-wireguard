FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 DB_DIR=/app/db
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && mkdir -p /app/db && chown 10001:10001 /app/db
COPY bot.py panel.py database.py i18n.py ./
USER 10001:10001
CMD ["python", "bot.py"]
