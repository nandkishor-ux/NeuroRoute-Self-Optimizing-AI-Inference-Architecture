FROM python:3.12-slim

WORKDIR /app

COPY backend/requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt

COPY core /app/core
COPY backend /app/backend
COPY data /app/data
COPY results /app/results

RUN mkdir -p /app/logs /app/data/cache && chmod -R 777 /app/logs /app/data/cache

EXPOSE 7860

CMD ["uvicorn", "backend.main:app", "--host", "0.0.0.0", "--port", "7860"]