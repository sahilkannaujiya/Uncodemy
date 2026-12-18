FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd --system --uid 10001 guardian && mkdir -p /data/reports && chown -R guardian:guardian /data
COPY guardian ./guardian
COPY sql ./sql
COPY seeds ./seeds
USER guardian
EXPOSE 8000
CMD ["uvicorn","guardian.web:app","--host","0.0.0.0","--port","8000"]
