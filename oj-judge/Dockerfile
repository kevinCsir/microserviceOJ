ARG IMAGE_PREFIX=
FROM ${IMAGE_PREFIX}python:3.12-slim
WORKDIR /app
RUN apt-get update \
    && apt-get install -y --no-install-recommends docker.io docker-cli \
    && rm -rf /var/lib/apt/lists/*
COPY oj-judge/requirements.txt requirements.txt
RUN pip install --no-cache-dir -r requirements.txt
COPY oj-judge/app ./app
COPY proto /proto
CMD ["python", "-m", "app.worker"]
