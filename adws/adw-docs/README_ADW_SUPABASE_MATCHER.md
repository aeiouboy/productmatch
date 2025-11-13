# ADW: Supabase Product Matcher

## Overview

This ADW (AI Developer Workflow) script enables interactive product matching validation using:
- **Supabase** for fresh product data (7,760+ products)
- **Vector search** for candidate filtering (pgvector + CLIP embeddings)
- **Claude Code** (you) for intelligent match validation

## Files

- `adw_supabase_matcher.py` - Main interactive ADW script
- `test_adw_basic.py` - Basic connection test script

## How It Works

1. **Loads Thai Watsadu products** from Supabase (configurable limit)
2. **For each product**, gets top 15 candidate matches using vector search
3. **Presents batches** of 10 products to Claude for validation
4. **You validate** matches by providing JSON feedback
5. **Saves results** progressively with checkpoint support
6. **Resumes automatically** if interrupted

## Prerequisites

```bash
# Ensure dependencies are installed
source .venv/bin/activate
pip install rich

# Verify Supabase connection
python3 adws/test_adw_basic.py

# Expected output:
# ✓ Client initialized
# ✓ Loaded 3 Thai Watsadu products
# ✓ Loaded 3 HomePro products
# ✓ All tests passed!
```

## Configuration

Edit the constants in `adw_supabase_matcher.py`:

```python
BATCH_SIZE = 10  # Products per validation batch
MAX_PRODUCTS = 10  # Total products to process (10 for testing, 1000 for production)
CANDIDATES_PER_PRODUCT = 15  # Top N candidates from vector search
```

## Usage

### 1. Run the ADW Script

```bash
source .venv/bin/activate
python3 adws/adw_supabase_matcher.py
```

### 2. For Each Batch

The script will:
1. Load 10 Thai Watsadu products
2. Fetch vector search candidates for each
3. Display formatted batch information
4. Wait for your JSON validation

### 3. Provide Validation

When prompted, provide JSON in this format:

```json
{
  "batch_results": [
    {
      "product_index": 0,
      "product_key": "73003be0ea75",
      "validated_matches": [
        {
          "candidate_key": "a747ae3b4ac3",
          "is_match": true,
          "confidence": 0.85,
          "reasoning": "Same brand and category, different size specification"
        }
      ]
    }
  ]
}
```

**Press Ctrl+D when done pasting JSON**

### 4. Results

Results are saved to:
- `apps/output/claude_validated_matches.json` - Final results
- `apps/output/.claude_matcher_checkpoint.json` - Progress checkpoint
- `apps/output/.claude_prompts/batch_XXX.md` - Batch prompts for reference

## Resume Capability

If interrupted, simply run the script again:

```bash
python3 adws/adw_supabase_matcher.py
```

It will automatically:
- Load the checkpoint
- Skip already processed products
- Continue from where you left off

## Analyze Results

After completing validation, analyze the results:

```bash
python3 apps/analyze_claude_results.py
```

This will:
- Calculate precision, recall, and F1-score
- Compare against ground truth
- Compare against Gemini results (if available)
- Generate detailed report: `apps/output/claude_validation_report.json`

## Expected Performance

- **Target F1-Score:** 35-50% (vs baseline 14.82%)
- **Processing Time:** ~2-3 hours for 1,000 products (interactive)
- **Cost:** $0 (uses Claude Code session)

## Output Format

### claude_validated_matches.json

```json
[
  {
    "product_index": 0,
    "product_key": "73003be0ea75",
    "validated_matches": [
      {
        "candidate_key": "a747ae3b4ac3",
        "is_match": true,
        "confidence": 0.85,
        "reasoning": "Same brand, different specifications"
      }
    ]
  }
]
```

## Troubleshooting

### Import Errors

If you see `ModuleNotFoundError`, ensure you're running from the project root:

```bash
cd /Users/tachongrak/Projects/productmatch
python3 adws/adw_supabase_matcher.py
```

### Supabase Connection Issues

Test the connection:

```bash
python3 adws/test_adw_basic.py
```

Verify environment variables:

```bash
grep SUPABASE .env
# Should show:
# NEXT_PUBLIC_SUPABASE_URL=https://...
# NEXT_PUBLIC_SUPABASE_ANON_KEY=eyJ...
```

### Vector Search Timeout

If vector search takes too long:
1. Check if RPC functions are created (see `apps/database/verify_rpc_functions.py`)
2. Verify HNSW indexes exist (see `CLAUDE.md` troubleshooting section)
3. Reduce `CANDIDATES_PER_PRODUCT` to 10

### JSON Parse Errors

Ensure:
- JSON is valid (use jsonlint.com to validate)
- All strings are quoted
- No trailing commas
- Press Ctrl+D after pasting

## Next Steps

After completing validation:

1. **Analyze results:**
   ```bash
   python3 apps/analyze_claude_results.py
   ```

2. **Compare with ground truth:**
   - Check precision, recall, F1-score
   - Identify patterns in correct/incorrect matches

3. **Iterate if needed:**
   - Adjust vector search weights
   - Modify candidate filtering
   - Re-run with different parameters

4. **Save to Supabase (optional):**
   - Create `validated_matches` table
   - Insert results for persistence
   - Enable web dashboard viewing

## Development

To modify the script:

1. **Change batch size:** Edit `BATCH_SIZE` constant
2. **Change product limit:** Edit `MAX_PRODUCTS` constant
3. **Adjust vector search:** Modify `get_vector_candidates()` function
4. **Custom formatting:** Edit `format_batch_for_claude()` function

## References

- Spec: `specs/chore-claude-supabase-matcher-adw.md`
- Database docs: `apps/docs/SUPABASE_SETUP.md`
- Vector search: `apps/database/vector_search.py`
- Ground truth: `apps/test_awnser/ground_truth_cleaned.json`
