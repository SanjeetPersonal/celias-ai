#!/bin/bash
# ─────────────────────────────────────────────────────────────
# Push Celias AI to GitHub
# Run this from inside the celias-ai-github/ directory.
# Requires: git, gh (GitHub CLI) — install gh at https://cli.github.com
# ─────────────────────────────────────────────────────────────

set -e

REPO_NAME="celias-ai"
GITHUB_USER="SanjeetPersonal"

echo "→ Initialising git repo..."
git init
git add .
git commit -m "Initial commit: Celias AI V0 — architecture, engine, SDK skeleton"

echo "→ Creating GitHub repo (public)..."
# Uses gh CLI — run 'gh auth login' first if not already authenticated
gh repo create "$GITHUB_USER/$REPO_NAME" \
  --public \
  --description "Compliance & governance infrastructure for healthcare AI vendors" \
  --push \
  --source=.

echo ""
echo "✓ Done. Repo live at: https://github.com/$GITHUB_USER/$REPO_NAME"
