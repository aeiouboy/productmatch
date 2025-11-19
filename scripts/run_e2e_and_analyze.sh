#!/bin/bash
# Automated E2E Matching with Analysis
# Usage: ./scripts/run_e2e_and_analyze.sh [max_products]

set -e

MAX_PRODUCTS=${1:-100}
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"

echo "========================================="
echo "E2E Auto Matcher - Automated Run"
echo "========================================="
echo "Max products: $MAX_PRODUCTS"
echo ""

# Run E2E matcher
echo "▶ Running E2E matcher..."
cd "$PROJECT_ROOT"
./adws/adw_e2e_auto_matcher.py \
    --max-products "$MAX_PRODUCTS" \
    --use-attributes \
    --validation-model haiku \
    --max-candidates 15

# Find latest results file
LATEST_RESULTS=$(ls -t apps/output/e2e_results/workflow_*_results.json 2>/dev/null | head -1)

if [ -z "$LATEST_RESULTS" ]; then
    echo "❌ No results file found!"
    exit 1
fi

echo ""
echo "▶ Results saved to: $LATEST_RESULTS"
echo ""

# Analyze results
echo "▶ Analyzing results..."
python3 << ANALYSIS
import json

with open('$LATEST_RESULTS') as f:
    results = json.load(f)

with open('apps/product_master/ground_truth_master.json') as f:
    gt_data = json.load(f)

# Build GT map
gt_map = {}
for entry in gt_data:
    tw_key = entry.get('thaiwatsadu_hash_key')
    if tw_key and entry.get('has_homepro_match'):
        gt_map[tw_key] = entry.get('homepro_url')

# Calculate metrics
tp = fp = fn = 0
total_auto_accepted = 0
total_auto_rejected = 0

for tw_key, data in results.items():
    total_auto_accepted += len(data.get('auto_accepted', []))
    total_auto_rejected += len(data.get('auto_rejected', []))
    
    if tw_key not in gt_map:
        continue
    
    matches = data.get('auto_accepted', []) + data.get('validated_matches', [])
    found_urls = {m.get('candidate', m).get('url') for m in matches if m.get('candidate', m).get('url')}
    expected_url = gt_map.get(tw_key)
    
    if expected_url:
        if expected_url in found_urls:
            tp += 1
        else:
            fn += 1
            fp += len([u for u in found_urls if u != expected_url])

recall = (tp / (tp + fn) * 100) if (tp + fn) > 0 else 0
precision = (tp / (tp + fp) * 100) if (tp + fp) > 0 else 0
f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) > 0 else 0

print("=" * 60)
print("RESULTS SUMMARY")
print("=" * 60)
print(f"Products Processed: {len(results)}")
print(f"Auto-accepted: {total_auto_accepted}")
print(f"Auto-rejected: {total_auto_rejected}")
print()
print(f"True Positives:  {tp}")
print(f"False Positives: {fp}")
print(f"False Negatives: {fn}")
print()
print(f"Recall:    {recall:.1f}%")
print(f"Precision: {precision:.1f}%")
print(f"F1-Score:  {f1:.1f}%")
print("=" * 60)

# Status indicator
if recall >= 90:
    print("\n🎉 EXCELLENT! Recall ≥ 90% (target achieved)")
elif recall >= 75:
    print(f"\n✅ GOOD! Recall ≥ 75% (working correctly)")
elif recall >= 50:
    print(f"\n⚠️  ACCEPTABLE - Recall ≥ 50%")
else:
    print(f"\n❌ POOR - Recall < 50% (needs investigation)")
ANALYSIS

echo ""
echo "✓ Analysis complete!"
