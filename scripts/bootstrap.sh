#!/usr/bin/env bash
set -euo pipefail

# Install JS dependencies
if command -v pnpm >/dev/null 2>&1; then
  pnpm install
else
  npm install -g pnpm
  pnpm install
fi

# Install Python dependencies
cd apps/backend
if command -v poetry >/dev/null 2>&1; then
  poetry install
else
  pip install "poetry>=1.7.0"
  poetry install
fi
