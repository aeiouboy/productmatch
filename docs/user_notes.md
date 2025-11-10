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