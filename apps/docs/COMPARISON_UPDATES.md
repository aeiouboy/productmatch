# Compare Matches Script Updates

## Summary of Changes

The `compare_matches.py` script has been significantly enhanced to provide clearer insights and better analysis of matching accuracy for the 5 specified retailers: **HomePro, DoHome, Boonthavorn, GlobalHouse, MegaHome**.

## Key Improvements

### 1. **Retailer Filtering**
- Automatically filters to only the 5 specified retailers from `matching_config.py`
- Can still override with `--retailers` flag if needed

### 2. **Unmapped Product Tracking**
- **NEW**: Tracks products in `test_answer.json` that don't exist in Thaiwatsadu master data
- These products are **EXCLUDED** from accuracy calculations (as requested)
- Shows clear warning about unmapped products
- Displays count of skipped matches by retailer
- Provides sample list of unmapped products for reference

### 3. **Enhanced Results Display**
- **Clear Match Statistics**:
  - Total matches from test_answer.json
  - Matches with master data vs unmapped
  - True Positives, False Positives, False Negatives with clear labels
  - Total evaluated count

- **Better Metric Explanations**:
  - Each metric (Precision, Recall, F1, Accuracy) includes plain English explanation
  - Shows impact on user experience
  - Provides context for what numbers mean

- **Per-Retailer Breakdown**:
  - Clear display of correct vs missed vs wrong matches
  - Side-by-side metrics for easy comparison

### 4. **Detailed Mismatch Analysis**
- **False Negatives (Missed Matches)**:
  - Count by retailer
  - Sample cases showing what should have matched
  - Includes expected product name, brand, SKU

- **False Positives (Wrong Matches)**:
  - Count by retailer
  - Identifies HIGH CONFIDENCE ERRORS (>80%) - most critical to fix
  - Shows what was incorrectly matched

- **Root Cause Analysis**:
  - Identifies if algorithm is too strict or too loose
  - Pinpoints problematic retailers
  - Highlights systematic issues

### 5. **Actionable Recommendations**
- **Prioritized Recommendations**:
  - 🔴 CRITICAL: High confidence errors
  - 🟠 HIGH: Major accuracy issues
  - 🟡 MEDIUM: Retailer-specific problems
  - 🟢 LOW: Minor improvements

- **Each Recommendation Includes**:
  - What the issue is
  - Why it matters (impact)
  - What to do about it (suggestion)

- **Next Steps Section**:
  - Clear action items to improve matching
  - Focuses on highest priority items first

### 6. **Better Sample Display**
- **Correct Matches**: Shows algorithm working well
- **Incorrect Matches**: "Why did these match?" - helps identify algorithm weaknesses
- **Missed Matches**: "Why didn't these match?" - shows where algorithm is too strict

## Usage

```bash
# Run with default settings (5 retailers, threshold from config)
python3 apps/test_script/compare_matches.py

# Run with verbose output to see detailed progress
python3 apps/test_script/compare_matches.py --verbose

# Run with custom confidence threshold
python3 apps/test_script/compare_matches.py --threshold 70

# Run for specific retailers only
python3 apps/test_script/compare_matches.py --retailers HomePro DoHome
```

## Output Files

1. **comparison_summary.txt** - Human-readable report with:
   - Data coverage information
   - Overall metrics with clear explanations
   - Per-retailer breakdown
   - Mismatch analysis
   - Prioritized recommendations
   - Sample cases

2. **comparison_report.json** - Detailed JSON with:
   - All metrics and analysis
   - Complete lists of matches/mismatches
   - Mismatch patterns
   - Recommendations data
   - Unmapped products list

## Key Features for Accuracy Improvement

### Clear Data Scope
- Shows exactly what data is being evaluated
- Clearly indicates products excluded due to missing master data
- No confusion about what's included in accuracy calculations

### Root Cause Identification
- Analyzes WHY matches failed
- Identifies patterns in failures
- Suggests specific improvements based on actual failure modes

### Prioritized Action Items
- Not just "what's wrong" but "what to fix first"
- Impact-driven recommendations
- Retailer-specific guidance

### Continuous Improvement Loop
- Run script after each algorithm change
- Compare metrics to see improvement
- Focus on worst-performing areas

## Example Insights You'll Get

1. "Algorithm is missing 45% of valid matches (low recall)" → Suggests relaxing criteria
2. "HomePro has 20 missed matches" → Suggests retailer-specific tuning
3. "15 high confidence errors above 80%" → Critical issues in algorithm
4. "12 products in test data not in master" → Data quality issue to fix

## Next Steps

1. Run the script with current matching results
2. Review the prioritized recommendations
3. Focus on CRITICAL and HIGH priority issues first
4. Make algorithm adjustments
5. Re-run to measure improvement
6. Repeat until desired accuracy is reached
