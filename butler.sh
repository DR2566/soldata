#!/usr/bin/env bash
# Run butler from the repo venv, even before `./run.sh install` created the `butler` script.
cd "$(dirname "${BASH_SOURCE[0]}")" && exec .venv/bin/python -m butler "$@"
