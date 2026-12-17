#!/bin/sh
set -e

python -m scripts.seed_db

exec "$@"
