#!/bin/bash
# Clean E2E matcher cache files
# Run this before starting a new E2E matching run

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"

echo "🧹 Cleaning E2E matcher cache files..."

# Clean checkpoint files
if [ -f "$PROJECT_ROOT/apps/output/.pure_llm_matcher_checkpoint.json" ]; then
    rm "$PROJECT_ROOT/apps/output/.pure_llm_matcher_checkpoint.json"
    echo "✓ Removed pure LLM matcher checkpoint"
fi

if [ -f "$PROJECT_ROOT/apps/output/.e2e_auto_matcher_checkpoint.json" ]; then
    rm "$PROJECT_ROOT/apps/output/.e2e_auto_matcher_checkpoint.json"
    echo "✓ Removed E2E auto matcher checkpoint"
fi

# Clean batch prompts
if ls "$PROJECT_ROOT/apps/output/.claude_prompts"/*.md 1> /dev/null 2>&1; then
    rm "$PROJECT_ROOT/apps/output/.claude_prompts"/*.md
    echo "✓ Removed batch prompt files"
fi

# Clean output files (optional - uncomment if needed)
# if [ -f "$PROJECT_ROOT/apps/output/pure_llm_matches.json" ]; then
#     rm "$PROJECT_ROOT/apps/output/pure_llm_matches.json"
#     echo "✓ Removed pure LLM matches output"
# fi

echo ""
echo "✨ Cache cleaned! Safe to run:"
echo "   uv run adws/adw_e2e_auto_matcher.py --max-products N --retailers RETAILER"
