# Chore: Add --full-catalog Mode to E2E Auto Matcher

## Metadata
adw_id: `1821d273`
prompt: `Add --full-catalog mode to E2E auto matcher to use real TW catalog as input source instead of GT-filtered products. When enabled: 1) Load products from apps/product_master/thaiwatsadu_products.json, 2) Use GT only for validation/answer checking (not filtering), 3) Report how many products have GT answers vs unknown. This separates INPUT (real catalog) from VALIDATION (GT answers).`

## Chore Description

Add a new `--full-catalog` mode to the E2E auto matcher that changes the input source from ground-truth-filtered products to the full Thai Watsadu catalog. Currently, the matcher only processes products that have known ground truth answers (filtered at line 2125 in `adw_e2e_auto_matcher.py`). This creates an artificial constraint that doesn't reflect real-world usage.

The new mode will:
1. **Input Source**: Load ALL products from `apps/product_master/thaiwatsadu_products.json` instead of filtering by `ground_truth_urls`
2. **Validation/Answer Checking**: Continue using ground truth data to check answers for products that have known matches
3. **Unknown Coverage Reporting**: Track and report metrics for products with/without ground truth answers
4. **Backward Compatibility**: Default behavior remains unchanged (GT-filtered mode)

This separation allows testing the matcher's performance on:
- Known products (with GT answers) - precision/recall metrics available
- Unknown products (no GT answers) - match quality estimates only
- Real-world catalog coverage (all 5,179 TW products, not just ~800 with GT)

## Relevant Files

**Existing Files to Modify:**
- `adws/adw_e2e_auto_matcher.py` - Main E2E matcher script
  - Add `--full-catalog` CLI flag
  - Modify product loading logic (Phase 1, lines 2048-2153)
  - Update validation/metrics logic to handle unknown products
  - Add coverage reporting (GT vs non-GT products)
  - Update configuration panel to show catalog mode

**Files for Reference (Read-only):**
- `apps/product_master/thaiwatsadu_products.json` - Full Thai Watsadu catalog (5,179 products)
- `apps/test_awnser/test_awnser.json` - Centralized ground truth data
- `apps/test_awnser/ground_truth_by_retailer/` - Per-retailer ground truth files
- `CLAUDE.md` - Project documentation (update examples section)

### New Files
None - this is a feature enhancement to existing script

## Step by Step Tasks

### 1. Add CLI Flag and Configuration
- Add `--full-catalog` boolean flag to Click command options (around line 1838)
- Add to `main()` function signature and docstring
- Include in workflow configuration saving (line 2017-2033)
- Display in configuration panel (line 1952-1999)

### 2. Modify Product Loading Logic (Phase 1)
- **Current behavior** (line 2124-2128): Filter products by `ground_truth_urls`
  ```python
  all_products = [p for p in tw_all_products if p.get('url') in ground_truth_urls]
  ```
- **New behavior** when `--full-catalog` enabled:
  ```python
  if full_catalog:
      all_products = tw_all_products  # Use entire catalog
  else:
      all_products = [p for p in tw_all_products if p.get('url') in ground_truth_urls]
  ```
- Update console messages to indicate catalog mode vs GT-filtered mode
- Keep `ground_truth_urls` set loaded regardless of mode (needed for validation)

### 3. Create Ground Truth Coverage Tracking
- Create a mapping of product URLs to ground truth status:
  ```python
  gt_coverage_map = {url: True for url in ground_truth_urls}
  ```
- For each product, track whether it has ground truth answer available
- Add to product processing context/state

### 4. Update Metrics and Validation Logic
- **Validation Phase**: Continue to check against ground truth for products that have GT answers
- **Metrics Calculation**:
  - Calculate precision/recall ONLY for products with GT answers
  - Report separately: "Known Products (with GT)" vs "Unknown Products (no GT)"
  - Add new metric: "GT Coverage %" = (products_with_gt / total_products)
- Modify existing validation code to skip GT validation for unknown products (no error, just mark as "unknown")

### 5. Add Coverage Reporting
- At workflow start (Phase 1), report:
  - Total products loaded: X
  - Products with GT answers: Y (Z%)
  - Products without GT answers: W (Q%)
- At workflow end (final metrics), report separately:
  - **Known Products (with GT)**: precision, recall, F1
  - **Unknown Products (no GT)**: match count, avg confidence
  - **Overall**: total matches, avg confidence across all products

### 6. Update Console Output and Logging
- Modify progress messages to distinguish GT vs non-GT products
- Add warning when processing unknown products: "[yellow]Product has no GT answer - match quality unknown[/yellow]"
- Update final summary table to show GT coverage metrics

### 7. Update Documentation
- Add usage examples to `CLAUDE.md` under "E2E Auto Matcher" section:
  ```bash
  # Test on full catalog (all 5,179 TW products)
  ./adws/adw_e2e_auto_matcher.py --full-catalog --max-products 100

  # Compare GT-filtered vs full catalog
  ./adws/adw_e2e_auto_matcher.py --max-products 50  # GT-filtered (default)
  ./adws/adw_e2e_auto_matcher.py --full-catalog --max-products 50  # Full catalog
  ```
- Document expected behavior: GT coverage ~15-20% (800/5179 products)

### 8. Test and Validate
- Run with `--full-catalog` on small subset (20 products)
- Verify products without GT don't cause errors
- Verify metrics still calculated correctly for products with GT
- Compare results: GT-filtered vs full-catalog mode
- Check output files have correct structure

## Validation Commands

Execute these commands to validate the chore is complete:

```bash
# Syntax validation
python3 -m py_compile adws/adw_e2e_auto_matcher.py

# Test full-catalog mode with small sample
./adws/adw_e2e_auto_matcher.py --full-catalog --max-products 10 --dry-run

# Verify GT coverage reporting shows ~15-20% coverage
./adws/adw_e2e_auto_matcher.py --full-catalog --max-products 50 --verbose 2>&1 | grep -i "coverage"

# Compare GT-filtered vs full-catalog (expect same precision/recall on known products)
./adws/adw_e2e_auto_matcher.py --max-products 20 --retailers HomePro
./adws/adw_e2e_auto_matcher.py --full-catalog --max-products 20 --retailers HomePro

# Check output structure includes GT coverage metrics
ls -lh apps/output/e2e_results/workflow_*_final_report.json
```

## Notes

**Key Design Principle**: Separate INPUT (what products to match) from VALIDATION (what answers we know are correct)

**Current Limitation**: The matcher only tests on ~800 products with known GT answers out of 5,179 total TW products (~15% coverage). This creates unrealistic precision/recall metrics because we're cherry-picking products we know have matches.

**Expected Impact**:
- **Precision**: May decrease (false positives on unknown products won't be caught)
- **Recall**: May decrease (false negatives on unknown products won't be caught)
- **Real-world readiness**: Significantly improved (tests on actual catalog, not curated subset)
- **GT coverage visibility**: Shows how much of catalog has been validated

**Backward Compatibility**: Default behavior unchanged - GT-filtered mode remains the default. Users must explicitly opt-in to `--full-catalog` mode.

**Future Enhancement**: Could add `--min-gt-coverage` threshold to ensure sufficient validation coverage (e.g., require ≥30% GT coverage before reporting metrics).
