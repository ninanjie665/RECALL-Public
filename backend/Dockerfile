FROM python:3.12-slim
WORKDIR /srv
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && apt-get update && apt-get install -y --no-install-recommends libreoffice-writer libreoffice-impress tesseract-ocr tesseract-ocr-chi-sim && rm -rf /var/lib/apt/lists/* && useradd -m recall && mkdir /data && chown recall /data
COPY app app
COPY migrations migrations
COPY alembic.ini .
USER recall
CMD ["sh","-c","alembic upgrade head && exec uvicorn app.main:app --host 0.0.0.0 --port 8000"]
