# Chore: Revert Selection Bias Fix in E2E Auto Matcher

## Metadata
adw_id: `e2f68001`
prompt: `REVERT the selection bias fix in adws/adw_e2e_auto_matcher.py lines 1431-1462. Go BACK to the original approach: filter all_products to ONLY include products where product_key exists in ground_truth_products (has_homepro_match=true). This ensures we test on products that we KNOW have matches, for fair comparison with previous 35% recall baseline. Keep the ground truth loading logic but restore the filtering: all_products = [p for p in tw_all_products if p.get('product_key') in ground_truth_products]`

## Chore Description

The selection bias fix implemented in `chore-14368b36` changed the E2E auto matcher to test on ALL Thai Watsadu products (unbiased sampling). However, this makes it impossible to fairly compare with the previous 35% recall baseline, which was measured on products known to have matches.

This chore reverts to the original filtering approach:
- **Current behavior** (lines 1431-1462): Load ALL products from thaiwatsadu_products.json without filtering
- **Target behavior**: Filter to ONLY products where `product_key` exists in `ground_truth_products` (has_homepro_match=true)

**Rationale for Revert:**
- Fair baseline comparison requires testing on the same product set
- The 35% recall baseline was measured on products with known matches
- Testing on products without matches dilutes the recall metric and makes comparison invalid
- Ground truth filtering ensures we test on products where we can actually measure performance

## Relevant Files

- **adws/adw_e2e_auto_matcher.py** (lines 1431-1462): Contains the unfiltered loading logic that needs to be reverted to filtered approach
- **apps/product_master/ground_truth_master.json**: Contains validation entries with `has_homepro_match=true` flag (used for filtering)
- **apps/product_master/thaiwatsadu_products.json**: Source file with all Thai Watsadu products (will be filtered)

### New Files
None - this is a code modification only.

## Step by Step Tasks
IMPORTANT: Execute every step in order, top to bottom.

### 1. Restore Product Filtering Logic

- Locate lines 1431-1435 in `adws/adw_e2e_auto_matcher.py` where products are loaded without filtering
- Replace the unfiltered loading:
  ```python
  # Load full Thai Watsadu product data (no filtering for unbiased selection)
  with open(thaiwatsadu_file, "r", encoding="utf-8") as f:
      all_products = json.load(f)
  ```
- With filtered loading:
  ```python
  # Load full Thai Watsadu product data and filter to ground truth products
  with open(thaiwatsadu_file, "r", encoding="utf-8") as f:
      tw_all_products = json.load(f)

  # Filter to ONLY products with ground truth matches for fair baseline comparison
  all_products = [p for p in tw_all_products if p.get('product_key') in ground_truth_products]
  ```

### 2. Update Console Output Messages

- Change line ~1435 console message from:
  ```python
  console.print(f"[cyan]→ Loaded {len(all_products)} products from thaiwatsadu_products.json (no filtering)[/cyan]")
  ```
- To:
  ```python
  console.print(f"[cyan]→ Loaded {len(tw_all_products)} total products from thaiwatsadu_products.json[/cyan]")
  console.print(f"[cyan]→ Filtered to {len(all_products)} products with has_homepro_match=true[/cyan]")
  ```

### 3. Update Random Selection Messages

- Locate lines 1450-1460 where random selection statistics are displayed
- Change the selection message from:
  ```python
  console.print(f"[cyan]→ Selected {len(all_products)} random products from thaiwatsadu_products.json[/cyan]")
  console.print(f"[cyan]→ Ground truth available for {gt_count}/{len(all_products)} products ({gt_coverage:.1f}% coverage)[/cyan]")
  ```
- To:
  ```python
  console.print(f"[cyan]→ Randomly selected {len(all_products)} products from filtered set[/cyan]")
  ```
- Remove the `gt_count` and `gt_coverage` calculation (lines ~1456-1457) as it's redundant when all products have ground truth

### 4. Update Final Loading Message

- Change line ~1462 from:
  ```python
  console.print(f"[green]✓ Loaded {len(all_products)} Thai Watsadu products for testing (ground truth used only for validation when available)[/green]")
  ```
- To:
  ```python
  console.print(f"[green]✓ Loaded {len(all_products)} Thai Watsadu products with ground truth matches for testing[/green]")
  ```

### 5. Validate the Changes

- Run syntax check: `python3 -m py_compile adws/adw_e2e_auto_matcher.py`
- Test with small sample: `./adws/adw_e2e_auto_matcher.py --max-products 10 --dry-run`
- Verify console output shows:
  - "Loaded X total products from thaiwatsadu_products.json" (X = ~5179)
  - "Filtered to Y products with has_homepro_match=true" (Y = ~3746)
  - "Randomly selected 10 products from filtered set"
- Confirm all selected products have ground truth available

## Validation Commands

Execute these commands to validate the chore is complete:

```bash
# 1. Check Python syntax
python3 -m py_compile adws/adw_e2e_auto_matcher.py

# 2. Test with dry-run to verify filtering is restored
./adws/adw_e2e_auto_matcher.py --max-products 20 --dry-run

# Expected output:
# - "Loaded ~5179 total products from thaiwatsadu_products.json"
# - "Filtered to ~3746 products with has_homepro_match=true"
# - "Randomly selected 20 products from filtered set"
# - All 20 products should have ground truth available

# 3. Verify filtering logic by checking product count
grep -A 5 "all_products = \[p for p in" adws/adw_e2e_auto_matcher.py

# Should show: all_products = [p for p in tw_all_products if p.get('product_key') in ground_truth_products]

# 4. Run actual test with small sample to confirm behavior
./adws/adw_e2e_auto_matcher.py --max-products 10

# 5. Compare recall with previous baseline (should be comparable to 35%)
# Check final metrics in output to ensure fair comparison is possible
```

## Notes

- **Purpose of Revert**: Restore fair comparison with 35% recall baseline by testing on the same product set (products with known matches)
- **Impact on Metrics**: Recall/precision will be measured on products with ground truth only, making results comparable to previous benchmarks
- **Product Count**: After filtering, expect ~3746 products (those with `has_homepro_match=true`) instead of all ~5179
- **Random Selection**: Still uses random sampling, but from the filtered set of products with ground truth
- **Ground Truth Coverage**: 100% of tested products will have ground truth (by design), making validation reliable
- **Baseline Comparison**: This enables apples-to-apples comparison with the previous 35% recall baseline
