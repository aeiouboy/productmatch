# Chore: Restructure E2E Auto Matcher to Use Tiered Matching Strategy

## Metadata
adw_id: `cfacc3b5`
prompt: `Restructure adws/adw_e2e_auto_matcher.py to use tiered matching strategy instead of fuzzy-first: 1) Phase 2a - Exact Match Tier: Add try_exact_match() that checks for exact SKU, product code, or barcode matches first, mark these as 100% confidence matches, 2) Phase 2b - Vector Search Tier: Add try_vector_search() using Supabase pgvector (apps/database/vector_search.py) to find top 10 semantically similar products with >80% similarity threshold, this replaces fuzzy matching as primary method, 3) Phase 2c - Fuzzy Fallback Tier: Only run fuzzy matching (_process_single_product_fuzzy) for products that failed Tiers 1 and 2, apply multi-algorithm similarity (cosine+token+sequence) only to this small subset, 4) Add performance tracking: log how many products matched at each tier, expected distribution: Tier 1 (30%), Tier 2 (60%), Tier 3 (10%), 5) Update Phase 2 to execute tiers sequentially with early exit, maintain all existing text normalization improvements, 6) Add --skip-fuzzy flag to disable Tier 3 entirely for testing. Expected performance: <30 seconds for 20 products (vs current 3+ minutes), maintain 90% recall, improve to 70%+ precision due to better semantic matching. Test with 20 products and report tier distribution.`

## Chore Description

Restructure the E2E auto matcher from a fuzzy-first matching strategy to a tiered matching strategy that prioritizes fast, high-confidence matches before falling back to slower methods. This will dramatically improve performance (3+ minutes → <30 seconds for 20 products) while maintaining 90% recall and improving precision to 70%+.

### Current Architecture (Fuzzy-First)
- **Phase 2**: Fuzzy matching runs for ALL products using `_find_fuzzy_matches()` and `_calculate_similarity()`
- **Performance**: 3+ minutes for 20 products due to expensive fuzzy comparisons on all 10,000+ competitor products
- **Precision**: ~60% (many false positives from fuzzy matching alone)

### New Architecture (Tiered Strategy)
1. **Tier 1 - Exact Match** (30% expected): Check SKU, product code, barcode for exact matches → 100% confidence
2. **Tier 2 - Vector Search** (60% expected): Use pgvector semantic similarity → fast, high precision
3. **Tier 3 - Fuzzy Fallback** (10% expected): Traditional fuzzy matching for remaining edge cases
4. **Early Exit**: Once a product matches in any tier, skip remaining tiers

### Benefits
- **Performance**: 10x+ speedup by avoiding fuzzy matching for most products
- **Precision**: Vector search provides better semantic matching than fuzzy alone
- **Scalability**: Vector search scales to millions of products via HNSW indexes
- **Observability**: Track which tier matched each product for insights

## Relevant Files

### Files to Modify

- **adws/adw_e2e_auto_matcher.py** (lines 1283-1395)
  - Current Phase 2 fuzzy matching logic
  - Add three new functions: `try_exact_match()`, `try_vector_search()`, `try_fuzzy_fallback()`
  - Restructure Phase 2 to execute tiers sequentially with early exit
  - Add tier distribution tracking and reporting

- **apps/matching_config.py** (lines 1-698)
  - Add new configuration section `TIERED_MATCHING_CONFIG`
  - Define thresholds for each tier
  - Configure vector search parameters

### Files to Reference (Read-Only)

- **apps/database/vector_search.py** (lines 1-1032)
  - `VectorSearch` class provides `find_similar_by_product_key()` and `find_similar_by_text()` methods
  - Already integrated with Supabase pgvector and HNSW indexes
  - Returns similarity scores (0-1 scale, higher is more similar)
  - Supports filtering by retailer, category, brand

- **apps/database/supabase_client.py** (lines 1-100+)
  - Database client initialization with retry logic
  - Connection pooling for performance

- **apps/database/database_config.py** (reference)
  - Vector search configuration: `VECTOR_SEARCH_LIMIT`, `VECTOR_SIMILARITY_THRESHOLD`
  - Default threshold: 0.7 (70% similarity)

- **apps/text_normalizer.py** (imported in auto matcher)
  - Already used for text normalization in fuzzy matching
  - Will be reused in Tier 1 exact match normalization

- **apps/ensemble_similarity.py** (imported in auto matcher)
  - Multi-algorithm similarity (cosine, jaccard, sequence)
  - Used in existing fuzzy matching, will be retained for Tier 3

### New Files

None - all changes are modifications to existing files.

## Step by Step Tasks

IMPORTANT: Execute every step in order, top to bottom.

### 1. Add Tiered Matching Configuration to `matching_config.py`

- Add new configuration section `TIERED_MATCHING_CONFIG` after line 698
- Define tier-specific settings:
  - `enabled`: Enable tiered matching strategy (default: True)
  - `tier1_enabled`: Enable exact match tier (default: True)
  - `tier2_enabled`: Enable vector search tier (default: True)
  - `tier3_enabled`: Enable fuzzy fallback tier (default: True)
  - `tier1_exact_fields`: Fields to check for exact matches (`['sku', 'product_code', 'barcode', 'model']`)
  - `tier2_vector_limit`: Max vector search results (default: 10)
  - `tier2_vector_threshold`: Min similarity for vector matches (default: 0.80)
  - `tier3_fuzzy_threshold`: Min similarity for fuzzy matches (default: 0.30, reuse existing)
  - `early_exit`: Stop processing once a tier finds matches (default: True)
- Add helper function `get_tiered_config()` to retrieve configuration
- Validate configuration: ensure thresholds are 0-1 range for vector, 0-100 for fuzzy

### 2. Implement Tier 1: Exact Match Function

- Add new function `try_exact_match(product: Dict, competitor_products: List[Dict]) -> List[Dict]` after line 581
- Implementation logic:
  - Extract exact match fields from `product`: SKU, product_code, barcode, model
  - Normalize fields using `normalize_product_name()` from text_normalizer
  - Iterate through `competitor_products` and check for exact matches on any field
  - For matches, return candidate dict with:
    - `overall_similarity`: 100.0 (perfect match)
    - `tier`: 1
    - `match_field`: which field matched (e.g., 'sku', 'model')
    - `confidence`: 1.0
- Return list of matches (empty list if none found)
- Add logging: `console.print(f"[cyan]  Tier 1 (Exact): Found {len(matches)} matches[/cyan]")`

### 3. Implement Tier 2: Vector Search Function

- Add new function `try_vector_search(product: Dict, max_candidates: int = 10, min_similarity: float = 0.80) -> List[Dict]` after Tier 1 function
- Import `VectorSearch` from `apps.database.vector_search` at top of file
- Implementation logic:
  - Initialize `VectorSearch()` client (cache instance to avoid repeated initialization)
  - Extract `product_key` from product dict
  - Call `vector_search.find_similar_by_product_key(product_key, limit=max_candidates, min_similarity=min_similarity, exclude_same_retailer=True)`
  - Map results to match candidate format:
    - Convert similarity score from 0-1 to 0-100 scale: `overall_similarity = result['similarity'] * 100`
    - Add metadata: `tier=2`, `match_method='vector_search'`
  - Handle errors gracefully (log warning and return empty list if vector search fails)
- Add logging: `console.print(f"[cyan]  Tier 2 (Vector): Found {len(matches)} matches[/cyan]")`
- Add error handling for database connection failures (return empty list, log warning)

### 4. Implement Tier 3: Fuzzy Fallback Function

- Add new function `try_fuzzy_fallback(product: Dict, competitor_products: List[Dict], **kwargs) -> List[Dict]` after Tier 2 function
- Wrap existing `_find_fuzzy_matches()` function with tier metadata
- Implementation logic:
  - Call existing `_find_fuzzy_matches(product, competitor_products, **kwargs)`
  - Add metadata to each result: `tier=3`, `match_method='fuzzy'`
  - Return results
- Add logging: `console.print(f"[cyan]  Tier 3 (Fuzzy): Found {len(matches)} matches[/cyan]")`
- Note: This tier uses all existing fuzzy matching logic (ensemble similarity, attribute matching, image matching)

### 5. Add Tier Distribution Tracking

- Add new data structure at top of `main()` function (after line 1128):
  ```python
  tier_stats = {
      'tier1_count': 0,  # Products matched in Tier 1
      'tier2_count': 0,  # Products matched in Tier 2
      'tier3_count': 0,  # Products matched in Tier 3
      'no_match_count': 0,  # Products with no matches
      'tier1_avg_candidates': [],  # List of candidate counts for averaging
      'tier2_avg_candidates': [],
      'tier3_avg_candidates': [],
  }
  ```
- Update tracking after each tier execution
- Calculate distribution percentages at end of Phase 2

### 6. Restructure Phase 2: Sequential Tiered Execution

- Locate Phase 2 fuzzy matching section (lines 1283-1395)
- Replace current fuzzy-first logic with tiered strategy:
  ```python
  console.print("\n[bold cyan]Phase 2: Tiered Product Matching[/bold cyan]")
  console.print("[cyan]→ Strategy: Exact Match (Tier 1) → Vector Search (Tier 2) → Fuzzy Fallback (Tier 3)[/cyan]")

  # Initialize vector search client once (reused across all products)
  vector_search = None
  if tier_config['tier2_enabled']:
      try:
          vector_search = VectorSearch()
          console.print("[green]✓ Vector search client initialized[/green]")
      except Exception as e:
          console.print(f"[yellow]⚠ Vector search initialization failed: {e}[/yellow]")
          console.print("[yellow]→ Will skip Tier 2 (vector search)[/yellow]")

  fuzzy_results = {}
  for product in track(products_to_process, description="Tiered matching"):
      product_key = product.get('product_key')
      candidates = []
      matched_tier = None

      # TIER 1: Exact Match
      if tier_config['tier1_enabled'] and tier_config['early_exit']:
          candidates = try_exact_match(product, competitor_products)
          if candidates:
              matched_tier = 1
              tier_stats['tier1_count'] += 1
              tier_stats['tier1_avg_candidates'].append(len(candidates))

      # TIER 2: Vector Search (only if Tier 1 failed or early_exit disabled)
      if not matched_tier and tier_config['tier2_enabled'] and vector_search:
          candidates = try_vector_search(
              product,
              max_candidates=tier_config['tier2_vector_limit'],
              min_similarity=tier_config['tier2_vector_threshold']
          )
          if candidates:
              matched_tier = 2
              tier_stats['tier2_count'] += 1
              tier_stats['tier2_avg_candidates'].append(len(candidates))

      # TIER 3: Fuzzy Fallback (only if Tiers 1-2 failed)
      if not matched_tier and tier_config['tier3_enabled']:
          candidates = try_fuzzy_fallback(
              product, competitor_products,
              max_candidates=max_candidates_setting,
              threshold=fuzzy_threshold_current,
              weights=weights,
              clip_matcher=clip_matcher,
              use_images=use_images,
              image_weight=image_weight,
              use_attributes=use_attributes,
              attribute_weight=attribute_weight,
              smart_image_matching=smart_image_matching
          )
          if candidates:
              matched_tier = 3
              tier_stats['tier3_count'] += 1
              tier_stats['tier3_avg_candidates'].append(len(candidates))

      # Track no-match cases
      if not candidates:
          tier_stats['no_match_count'] += 1

      # Pre-rank candidates (existing logic)
      ranked = _pre_rank_candidates(candidates, max_candidates=max_candidates_setting)
      fuzzy_results[product_key] = {
          'product': product,
          'candidates': ranked,
          'matched_tier': matched_tier,
      }
  ```

### 7. Add Tier Distribution Reporting

- After Phase 2 completion (after line 1395), add tier statistics report:
  ```python
  # Tier Distribution Report
  total_processed = len(products_to_process)
  console.print("\n[bold cyan]Tier Distribution Report[/bold cyan]")

  tier_table = Table(title="Matching Tier Statistics")
  tier_table.add_column("Tier", style="cyan")
  tier_table.add_column("Products", style="green", justify="right")
  tier_table.add_column("Percentage", style="yellow", justify="right")
  tier_table.add_column("Avg Candidates", style="blue", justify="right")

  # Tier 1 stats
  tier1_pct = (tier_stats['tier1_count'] / total_processed * 100) if total_processed > 0 else 0
  tier1_avg = sum(tier_stats['tier1_avg_candidates']) / len(tier_stats['tier1_avg_candidates']) if tier_stats['tier1_avg_candidates'] else 0
  tier_table.add_row("Tier 1 (Exact)", str(tier_stats['tier1_count']), f"{tier1_pct:.1f}%", f"{tier1_avg:.1f}")

  # Tier 2 stats
  tier2_pct = (tier_stats['tier2_count'] / total_processed * 100) if total_processed > 0 else 0
  tier2_avg = sum(tier_stats['tier2_avg_candidates']) / len(tier_stats['tier2_avg_candidates']) if tier_stats['tier2_avg_candidates'] else 0
  tier_table.add_row("Tier 2 (Vector)", str(tier_stats['tier2_count']), f"{tier2_pct:.1f}%", f"{tier2_avg:.1f}")

  # Tier 3 stats
  tier3_pct = (tier_stats['tier3_count'] / total_processed * 100) if total_processed > 0 else 0
  tier3_avg = sum(tier_stats['tier3_avg_candidates']) / len(tier_stats['tier3_avg_candidates']) if tier_stats['tier3_avg_candidates'] else 0
  tier_table.add_row("Tier 3 (Fuzzy)", str(tier_stats['tier3_count']), f"{tier3_pct:.1f}%", f"{tier3_avg:.1f}")

  # No match stats
  no_match_pct = (tier_stats['no_match_count'] / total_processed * 100) if total_processed > 0 else 0
  tier_table.add_row("No Match", str(tier_stats['no_match_count']), f"{no_match_pct:.1f}%", "-")

  console.print(tier_table)

  # Expected vs Actual comparison
  console.print(f"\n[bold cyan]Expected Distribution:[/bold cyan]")
  console.print(f"  Tier 1: 30%, Tier 2: 60%, Tier 3: 10%")
  console.print(f"\n[bold cyan]Actual Distribution:[/bold cyan]")
  console.print(f"  Tier 1: {tier1_pct:.1f}%, Tier 2: {tier2_pct:.1f}%, Tier 3: {tier3_pct:.1f}%")
  ```

### 8. Add --skip-fuzzy Command-Line Flag

- Add new CLI option after line 1064:
  ```python
  @click.option("--skip-fuzzy", is_flag=True, help="Disable Tier 3 fuzzy fallback (test vector search only)")
  ```
- Add parameter to `main()` function signature
- Update tier config based on flag:
  ```python
  # In main() after loading tier_config
  if skip_fuzzy:
      tier_config['tier3_enabled'] = False
      console.print("[yellow]⚠ Tier 3 (Fuzzy Fallback) disabled via --skip-fuzzy flag[/yellow]")
  ```

### 9. Update Configuration Panel Display

- Modify configuration panel in `main()` (lines 1130-1158) to include tier information:
  ```python
  config_text += f"\n[bold yellow]Tiered Matching Strategy[/bold yellow]\n"
  config_text += f"[cyan]  • Tier 1 (Exact):[/cyan] {'Enabled' if tier_config['tier1_enabled'] else 'Disabled'}\n"
  config_text += f"[cyan]  • Tier 2 (Vector):[/cyan] {'Enabled' if tier_config['tier2_enabled'] else 'Disabled'} (threshold: {tier_config['tier2_vector_threshold']})\n"
  config_text += f"[cyan]  • Tier 3 (Fuzzy):[/cyan] {'Enabled' if tier_config['tier3_enabled'] else 'Disabled'}\n"
  config_text += f"[cyan]  • Early Exit:[/cyan] {'Yes' if tier_config['early_exit'] else 'No'}\n"
  ```

### 10. Add Performance Timing for Each Tier

- Add timing variables at start of Phase 2:
  ```python
  tier_timing = {'tier1': 0.0, 'tier2': 0.0, 'tier3': 0.0}
  ```
- Wrap each tier execution with timing:
  ```python
  import time

  # Tier 1
  if tier_config['tier1_enabled']:
      tier1_start = time.time()
      candidates = try_exact_match(product, competitor_products)
      tier_timing['tier1'] += time.time() - tier1_start
  ```
- Report timing in tier distribution report:
  ```python
  console.print(f"\n[bold cyan]Tier Performance:[/bold cyan]")
  console.print(f"  Tier 1: {tier_timing['tier1']:.2f}s")
  console.print(f"  Tier 2: {tier_timing['tier2']:.2f}s")
  console.print(f"  Tier 3: {tier_timing['tier3']:.2f}s")
  console.print(f"  Total Phase 2: {sum(tier_timing.values()):.2f}s")
  ```

### 11. Update Summary Output to Include Tier Stats

- Modify final summary table (lines 1666-1677) to add tier breakdown row
- Add tier distribution to checkpoint data (lines 1598-1614) for resume functionality

### 12. Test and Validate Implementation

- Run with 20 products: `./adws/adw_e2e_auto_matcher.py --max-products 20`
- Verify tier distribution matches expected (Tier 1: ~30%, Tier 2: ~60%, Tier 3: ~10%)
- Verify performance improvement: <30 seconds total (vs 3+ minutes baseline)
- Run with --skip-fuzzy to test Tier 1+2 only: `./adws/adw_e2e_auto_matcher.py --max-products 20 --skip-fuzzy`
- Check tier distribution report shows correct statistics
- Verify early exit works: Tier 1 matches should not execute Tier 2/3
- Test vector search fallback: Verify graceful degradation if Supabase unavailable

## Validation Commands

Execute these commands to validate the chore is complete:

- `python3 -m py_compile adws/adw_e2e_auto_matcher.py` - Verify Python syntax
- `python3 -m py_compile apps/matching_config.py` - Verify config syntax
- `./adws/adw_e2e_auto_matcher.py --help` - Verify --skip-fuzzy flag appears
- `./adws/adw_e2e_auto_matcher.py --max-products 20 --dry-run` - Verify configuration loads
- `./adws/adw_e2e_auto_matcher.py --max-products 20` - Full test run with tier distribution
- `./adws/adw_e2e_auto_matcher.py --max-products 20 --skip-fuzzy` - Test without Tier 3

**Success Criteria:**
1. Tier distribution report displays after Phase 2
2. Performance <30 seconds for 20 products
3. Tier 1+2 coverage ≥90% (meaning ≤10% fall back to Tier 3)
4. --skip-fuzzy flag disables Tier 3 successfully
5. All existing hybrid matching features still work in Tier 3

## Notes

### Vector Search Database Requirements
- Requires Supabase database with pgvector extension and RPC functions
- Products must be ingested with embeddings: `python3 apps/database/product_ingestion.py`
- If RPC functions missing, vector search will fail gracefully and skip Tier 2
- Verify RPC functions exist: `python3 apps/database/verify_rpc_functions.py`

### Performance Expectations
- **Tier 1 (Exact)**: ~0.1s for 20 products (O(n) scan with normalized field comparison)
- **Tier 2 (Vector)**: ~0.5s for 20 products (pgvector HNSW index lookup)
- **Tier 3 (Fuzzy)**: ~2-3 minutes for 20 products (O(n×m) comparison, m=10,000 competitors)
- **Overall**: <30s for 20 products with 90% Tier 1+2 coverage

### Backward Compatibility
- All existing fuzzy matching features retained in Tier 3:
  - Ensemble similarity (cosine, jaccard, sequence)
  - Attribute matching
  - Image matching with CLIP
  - Smart image matching
  - Text normalization
- Configuration flags allow disabling individual tiers for testing
- `--skip-fuzzy` flag enables pure vector search testing

### Future Enhancements (Out of Scope)
- Tier 0: Cached results from previous runs
- Tier 2b: Hybrid vector search (multi-modal text+image embeddings)
- Adaptive thresholds based on category/retailer
- Parallel tier execution (instead of sequential)
