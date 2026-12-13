# Multi-stage ARM64-compatible Dockerfile for Spark Dashboard
# Builds the Rust backend and Node.js/TypeScript frontend from upstream source

FROM --platform=$BUILDPLATFORM node:20-bookworm-slim AS frontend-builder
RUN apt-get update && apt-get install -y --no-install-recommends git ca-certificates && rm -rf /var/lib/apt/lists/*
WORKDIR /src
RUN git clone --depth 1 https://github.com/niklasfrick/spark-dashboard.git .
WORKDIR /src/frontend
RUN npm ci && npm run build

FROM rust:1.95-bookworm AS backend-builder
RUN apt-get update && apt-get install -y --no-install-recommends pkg-config libssl-dev git ca-certificates && rm -rf /var/lib/apt/lists/*
WORKDIR /src
COPY --from=frontend-builder /src /src
RUN cargo build --release

FROM debian:bookworm-slim
RUN apt-get update && apt-get install -y --no-install-recommends     ca-certificates     libssl3     procps     && rm -rf /var/lib/apt/lists/*

COPY --from=backend-builder /src/target/release/spark-dashboard /usr/local/bin/spark-dashboard
COPY --from=frontend-builder /src/frontend/dist /usr/share/spark-dashboard/frontend

ENV SPARK_DASHBOARD_HOST=0.0.0.0
ENV SPARK_DASHBOARD_PORT=4000
ENV PORT=4000
ENV SPARK_DASHBOARD_DATA_DIR=/data
ENV SPARK_DASHBOARD_STATIC_DIR=/usr/share/spark-dashboard/frontend

VOLUME ["/data"]
EXPOSE 4000

ENTRYPOINT ["spark-dashboard"]
