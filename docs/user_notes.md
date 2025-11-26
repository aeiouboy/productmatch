## Supabase prodyct by retails
  ⎿  ✓ Complete Retailer Breakdown:
       Boonthavorn: 234 products
       Do Home: 1,234 products
       Global House: 207 products
       HomePro: 2,996 products
       Mega Home: 133 products
       Thai Watsadu: 5,179 products

     ✓ Total products: 9,983
     ✓ Expected: 9,983 products


1. Ingest Thai Watsadu products into Supabase:
  python3 apps/database/product_ingestion.py --verbose --use-service-role
  2. Then run the full workflow:
  ./scripts/run_workflow.sh --mode hybrid-llm --verbose

   cat apps/output/.matching_state/.matching_state_hybrid_*.json | jq '.progress'


   Products:

  - Thai Watsadu: 5,179 → 3,846 (-1,333, -25.7%)
  - HomePro: 3,743 → 3,743 (no changes)

  Ground Truth:

  - Total entries: 5,179 → 4,019 (-1,160)
  - Known matches: 3,071 → 2,569 (-502)
  - Match rate: 59.3% → 63.9% (+4.6pp improvement)

  Matching Scope:

  - Products to match: 3,846 Thai Watsadu products
  - Search pool: 3,743 HomePro products
  - Expected matches: 2,569 (66.8% of Thai Watsadu products)
  - Products without match: 1,450 (33.2%)

  Performance Targets:

  - 90% recall target: Find 2,312 matches (90% of 2,569)
  - Current 60% baseline: Finding ~1,541 matches
  - Gap to close: Need 770 additional matches

  The filtered dataset is cleaner and has a better match rate! Ready to use for
  testing your matcher configurations toward the 90% recall goal.


  uv run adws/adw_e2e_auto_matcher.py --max-products 10 --retailers HomePro --disable-auto-opt