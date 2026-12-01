FROM ghcr.io/astral-sh/uv:0.13.11 AS uv
FROM mcr.microsoft.com/devcontainers/python:1-3.13-bookworm
COPY --from=uv /uv /usr/local/bin/uv
