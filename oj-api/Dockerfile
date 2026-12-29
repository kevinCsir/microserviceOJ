ARG IMAGE_PREFIX=
ARG WEB_STAGE=web
FROM ${IMAGE_PREFIX}node:22-slim AS web
WORKDIR /web
COPY oj-web/package.json oj-web/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY oj-web/index.html oj-web/tsconfig.json oj-web/vite.config.ts ./
COPY oj-web/src ./src
RUN npm run build

FROM scratch AS prebuilt
COPY oj-web/dist /web/dist

FROM ${WEB_STAGE} AS web-assets

FROM ${IMAGE_PREFIX}python:3.12-slim
WORKDIR /app
COPY oj-api/requirements.txt requirements.txt
RUN pip install --no-cache-dir -r requirements.txt
COPY oj-api/app ./app
COPY proto /proto
COPY migrations /migrations
COPY --from=web-assets /web/dist ./app/web
CMD ["sh", "-c", "python -m app.migrate && exec uvicorn app.main:app --host 0.0.0.0 --port 8000"]
