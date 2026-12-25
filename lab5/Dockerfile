FROM docker:27.5.1-cli AS dockercli
FROM ghcr.io/astral-sh/uv:0.9.9 AS uvtool
FROM node:22-bookworm-slim AS nodecli
FROM ubuntu:24.04
ENV DEBIAN_FRONTEND=noninteractive
RUN apt-get update && apt-get install -y --no-install-recommends \
    ca-certificates curl git make postgresql-client-16 python3 python3-venv \
    && rm -rf /var/lib/apt/lists/*
COPY --from=nodecli /usr/local/bin/node /usr/local/bin/node
COPY --from=uvtool /uv /usr/local/bin/uv
COPY --from=dockercli /usr/local/bin/docker /usr/local/bin/docker
COPY --from=dockercli /usr/local/libexec/docker/cli-plugins/ /usr/local/libexec/docker/cli-plugins/
