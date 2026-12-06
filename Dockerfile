FROM python:3.12-slim-bookworm
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY server.py auth.py engine.py capture.py scout.py ai_advisor.py wavepilot.py showcase.py ./
COPY web ./web
COPY site ./site
RUN useradd --uid 10001 --create-home wavepilot && mkdir -p /data && chown wavepilot:wavepilot /data
USER 10001:10001
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 BIND=0.0.0.0 PORT=8000 MODE=demo DATA_DIR=/data/demo
EXPOSE 8000
ENTRYPOINT ["python", "-B", "wavepilot.py"]
