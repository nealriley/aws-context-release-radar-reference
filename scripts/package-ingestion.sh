#!/bin/sh
set -eu
mkdir -p build
stage=$(mktemp -d build/ingestion.XXXXXX)
uv export --locked --no-dev --no-emit-project --format requirements-txt > "$stage/requirements.txt"
uv pip install --require-hashes --only-binary :all: --python-version 3.13 \
    --python-platform x86_64-manylinux_2_17 --target "$stage" -r "$stage/requirements.txt"
cp -R src/ingest "$stage/"
mkdir "$stage/registry"
cp registry/corpus.json "$stage/registry/"
printf '%s\n' "$stage"
