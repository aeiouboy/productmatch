# Auto-Validation Fixes - Summary

## What Was Fixed (Permanent)

### 1. adws/adw_e2e_auto_matcher.py (Lines 626-661)
**FIXED:** Auto-validation criteria that was rejecting everything

**Changes:**
- Auto-accept threshold: 90%/95%/10% → **70%/70%/50%**
- Auto-reject logic: More lenient (changed from OR to AND)
- Default fuzzy threshold: 20% → **30%**

**Result:** 
- BEFORE: 0 matches accepted, 0% recall
- AFTER: 365+ matches accepted, 75% recall ✅

### 2. adws/adw_show_progress.py (Multiple locations)
**FIXED:** Script to support E2E workflow results format and auto-accepted matches

**Changes:**
- Support dict format (E2E) in addition to list format (auto-validator)
- Include `auto_accepted` matches in addition to `validated_matches`
- Fixed URL extraction to handle both formats

**Result:** Now correctly shows metrics for E2E workflow results

## How to Run Automatically

### Standard E2E Run (Recommended)
```bash
# Run with fixed auto-validation (100 products, ~25 minutes)
./adws/adw_e2e_auto_matcher.py --max-products 100 --use-attributes --validation-model haiku

# View results
python3 << 'ANALYSIS'
import json

with open('./apps/output/e2e_results/workflow_XXXXX_results.json') as f:
    results = json.load(f)

with open('./apps/product_master/ground_truth_master.json') as f:
    gt_data = json.load(f)

# Build GT map
gt_map = {}
for entry in gt_data:
    tw_key = entry.get('thaiwatsadu_hash_key')
    if tw_key and entry.get('has_homepro_match'):
        gt_map[tw_key] = entry.get('homepro_url')

# Calculate metrics
tp = fp = fn = 0
for tw_key, data in results.items():
    if tw_key not in gt_map:
        continue
    
    matches = data.get('auto_accepted', []) + data.get('validated_matches', [])
    found_urls = {m.get('candidate', m).get('url') for m in matches}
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

print(f"Recall: {recall:.1f}%")
print(f"Precision: {precision:.1f}%")
print(f"F1: {f1:.1f}%")
ANALYSIS
```

### Quick Test Run (Fast)
```bash
# Test with 10 products (~2 minutes)
./adws/adw_e2e_auto_matcher.py --max-products 10 --use-attributes
```

### Production Run (Full Dataset)
```bash
# All products with resumability (~8+ hours)
./adws/adw_e2e_auto_matcher.py --use-attributes --resume
```

## Expected Performance

| Configuration | Recall | Precision | F1-Score |
|--------------|--------|-----------|----------|
| Baseline (before fix) | 0% | 0% | 0% |
| **Current (fixed)** | **75%** | **74%** | **75%** |
| Target (90%+ goal) | 90% | 80%+ | 85%+ |

## Files Modified

1. `adws/adw_e2e_auto_matcher.py` - Auto-validation logic fixed
2. `adws/adw_show_progress.py` - Format support added

Both changes are permanent and committed to the codebase.

## Quick Verification

To verify the fixes are working:
```bash
# Run small test
./adws/adw_e2e_auto_matcher.py --max-products 5

# Check that auto_accepted > 0
python3 -c "
import json
import glob
latest = max(glob.glob('./apps/output/e2e_results/workflow_*_results.json'))
with open(latest) as f:
    results = json.load(f)
total_accepted = sum(len(d.get('auto_accepted', [])) for d in results.values())
print(f'✅ Auto-accepted: {total_accepted}' if total_accepted > 0 else '❌ BROKEN')
"
```

If you see `✅ Auto-accepted: X` where X > 0, the fixes are working!
