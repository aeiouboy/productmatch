# Supabase Setup Guide

This guide explains how to set up and configure the Supabase pgvector integration for product matching.

## Overview

The Supabase integration enables:
- **Vector-based semantic search** using pgvector extension
- **Scalable product storage** with 11,000+ products across 6 retailers
- **Hybrid matching** combining vector similarity, fuzzy text matching, and optional LLM validation
- **Improved accuracy** targeting F1-score of 45-55%+ (vs 23.95% baseline)

## Prerequisites

- Python 3.8+
- Supabase account (free tier works)
- Required dependencies installed (see Installation section)

## Installation

### 1. Install Dependencies

```bash
pip install -r requirements.txt
```

This installs:
- `supabase>=2.0.0` - Supabase Python client
- `pgvector>=0.2.0` - pgvector Python bindings
- `sentence-transformers>=2.2.0` - Multilingual embedding models
- `psycopg2-binary>=2.9.0` - PostgreSQL adapter

### 2. Configure Environment Variables

Add Supabase credentials to `.env`:

```bash
# Supabase Configuration
NEXT_PUBLIC_SUPABASE_URL=https://your-project.supabase.co
NEXT_PUBLIC_SUPABASE_ANON_KEY=your-anon-key
SUPABASE_SERVICE_ROLE_KEY=your-service-role-key  # Optional, for admin operations
```

Get these credentials from:
1. Go to your Supabase project dashboard
2. Navigate to Settings > API
3. Copy the Project URL and anon/public key

## Database Setup

### Option 1: Manual Setup (Recommended)

1. Open Supabase SQL Editor:
   - Go to your Supabase dashboard
   - Click "SQL Editor" in the left sidebar

2. Execute the schema:
   - Copy contents of `apps/database/supabase_schema.sql`
   - Paste into SQL Editor
   - Click "Run"

3. **Create RPC Functions (REQUIRED):**
   - Copy contents of `apps/database/migrations/create_rpc_function_find_similar_products.sql`
   - Paste into SQL Editor
   - Click "Run"
   - This creates 4 essential RPC functions for optimized vector search

4. Verify setup:
   ```bash
   python3 apps/database/supabase_client.py
   python3 apps/database/verify_rpc_functions.py
   ```

### Option 2: Automated Setup (Requires Connection String)

If you have the PostgreSQL connection string:

```bash
python3 apps/database/supabase_setup.py --connection-string "postgresql://..."
```

### Option 3: Get Setup Instructions

```bash
python3 apps/database/supabase_setup.py --instructions
```

## Schema Overview

The `products` table includes:

**Identifiers:**
- `id` (UUID) - Primary key
- `product_key` (TEXT, unique) - Product identifier (retailer_sku)
- `retailer` (TEXT) - Retailer name

**Product Information:**
- `name`, `brand`, `model`, `sku`, `category`, `description`
- `dimensions`, `volume`, `material`, `color`
- `current_price`, `original_price`
- `url`, `images` (JSONB), `scraped_at`

**Vector Embeddings (384-dimensional):**
- `name_embedding` - Embedding of product name
- `description_embedding` - Embedding of description
- `combined_embedding` - Embedding of name + brand + model + category

**Indexes:**
- B-tree indexes on retailer, brand, model, category
- HNSW vector indexes for fast similarity search

## Product Ingestion

### Dry Run (Preview)

Test ingestion without writing to database:

```bash
python3 apps/database/product_ingestion.py --dry-run --verbose
```

### Full Ingestion

Ingest all 11,007 products:

```bash
python3 apps/database/product_ingestion.py --verbose
```

Expected time: 5-10 minutes (depends on CPU for embedding generation)

### Partial Ingestion

Ingest specific retailers:

```bash
python3 apps/database/product_ingestion.py --retailers HomePro DoHome --verbose
```

### Ingestion with Service Role Key

For admin operations (required for some Supabase configurations):

```bash
python3 apps/database/product_ingestion.py --use-service-role --verbose
```

### Monitor Progress

The ingestion script provides real-time progress:
- Batch processing (100 products per batch)
- Embedding generation progress
- Success/failure counts
- Retailer breakdown
- Final report with statistics

### Output

Ingestion report shows:
```
=== Product Ingestion Report ===

Summary:
  Total Products: 11007
  Successful: 11007
  Failed: 0
  Skipped: 0

Retailers:
  - thaiwatsadu: 5179 products
  - homepro: 3743 products
  - dohome: 1441 products
  - boonthavorn: 244 products
  - globalhouse: 264 products
  - megahome: 136 products

Duration: 427.34 seconds
Rate: 25.76 products/second
```

## Vector Search

### Search by Text Query

```bash
python3 apps/database/vector_search.py --query "คีมล๊อคปากตรง SOLO" --limit 10
```

### Search by Product Key

Find products similar to a specific product:

```bash
python3 apps/database/vector_search.py --product-key "thaiwatsadu_12345" --limit 10
```

### Filter Search

Apply filters to narrow results:

```bash
python3 apps/database/vector_search.py \
  --query "hammer" \
  --category "เครื่องมือช่าง" \
  --brand "SOLO" \
  --limit 5
```

### Adjust Similarity Threshold

```bash
python3 apps/database/vector_search.py \
  --query "drill" \
  --min-similarity 0.8 \
  --limit 20
```

## Hybrid Matching

Combine vector search with fuzzy matching:

```bash
python3 apps/database/hybrid_matcher.py \
  --product-key "thaiwatsadu_12345" \
  --limit 10 \
  --verbose
```

### Enable LLM Validation

For uncertain matches (50-80% confidence):

```bash
python3 apps/database/hybrid_matcher.py \
  --product-key "thaiwatsadu_12345" \
  --use-llm \
  --verbose
```

### Save Results

```bash
python3 apps/database/hybrid_matcher.py \
  --product-key "thaiwatsadu_12345" \
  --output apps/output/hybrid_matches.json \
  --verbose
```

## Configuration

### Embedding Model

Default: `paraphrase-multilingual-MiniLM-L12-v2`
- Supports Thai language (50+ languages)
- 384-dimensional embeddings
- Fast inference (~40 products/second)

To change model, edit `apps/database/database_config.py`:

```python
EMBEDDING_MODEL_NAME = "your-model-name"
EMBEDDING_DIMENSION = 384  # Update if different
```

### Vector Search Parameters

Edit `apps/database/database_config.py`:

```python
VECTOR_SIMILARITY_THRESHOLD = 0.7  # Minimum similarity (0-1)
VECTOR_SEARCH_LIMIT = 50  # Max candidates for hybrid matching
```

### Hybrid Matching Weights

Edit `apps/database/database_config.py`:

```python
HYBRID_VECTOR_WEIGHT = 0.4   # Vector similarity weight
HYBRID_FUZZY_WEIGHT = 0.4    # Fuzzy matching weight
HYBRID_LLM_WEIGHT = 0.2      # LLM validation weight
```

## Troubleshooting

### Connection Errors

**Error:** `ValueError: NEXT_PUBLIC_SUPABASE_URL is not set`

**Solution:** Add Supabase credentials to `.env` file

### Schema Validation Failed

**Error:** `pgvector extension not found`

**Solution:** Run schema setup:
```bash
python3 apps/database/supabase_setup.py --instructions
```

### Embedding Generation Slow

**Issue:** Embedding generation taking > 1 minute per product

**Solutions:**
- Use GPU if available (edit `EMBEDDING_DEVICE = "cuda"` in config)
- Reduce batch size if running out of memory
- Use a smaller embedding model

### Import Errors

**Error:** `ModuleNotFoundError: No module named 'sentence_transformers'`

**Solution:**
```bash
pip install -r requirements.txt
```

### Low Similarity Scores

**Issue:** All similarity scores are below threshold

**Solutions:**
- Lower similarity threshold (edit `VECTOR_SIMILARITY_THRESHOLD`)
- Check that embeddings are generated correctly
- Verify source product has embeddings:
  ```bash
  python3 apps/database/supabase_client.py
  ```

### Database Permission Errors

**Error:** `Permission denied` or `insufficient privileges`

**Solutions:**
- Use service role key for admin operations
- Check Row Level Security (RLS) policies in Supabase dashboard
- Ensure anon key has SELECT permissions

### Image Embedding Insertion Failures

**Issue:** Image embeddings generated successfully but not inserted to database

**Symptoms:**
- Cache directory `apps/.cache/image_embeddings/` contains many `.pkl` files
- Database query shows 0 products with `image_embedding` values
- Error: `new row violates row-level security policy for table "products"`

**Root Cause:** Row Level Security (RLS) policies prevent the anon key from inserting image embedding data.

**Solution:** Use the service role key for ingestion:

```bash
# Re-ingest all products with service role key
python3 apps/database/product_ingestion.py --verbose --use-service-role

# Re-ingest specific retailers
python3 apps/database/product_ingestion.py --retailers HomePro DoHome --use-service-role
```

**Verification:**
```bash
# Check image embedding coverage
python3 -c "
from apps.database.supabase_client import SupabaseClient
client = SupabaseClient()
stats = client.get_statistics()
total = stats.get('total_products', 0)
with_images = stats.get('products_with_image_embeddings', 0)
coverage = (with_images / total * 100) if total > 0 else 0
print(f'Image embedding coverage: {with_images}/{total} ({coverage:.1f}%)')
"
```

**Note:** The `SUPABASE_SERVICE_ROLE_KEY` must be set in `.env` file to use the service role.

### Vector Search Timeouts / HTTP 500 Errors

**Issue:** Vector search or hybrid matching times out with HTTP 500 errors

**Symptoms:**
- `batch_hybrid_matcher.py` hangs and times out after 60 seconds
- Error: `ReadTimeout: HTTPSConnectionPool(host='...supabase.co', port=443): Read timed out`
- Log message: "RPC function 'find_similar_products' not available, falling back to Python calculation"

**Root Cause:** The `find_similar_products` RPC function (and related functions) don't exist in the database. The code falls back to fetching ALL products (10,000+) and calculating similarity in Python, which causes timeouts.

**Solution:** Create the missing RPC functions in Supabase SQL Editor:

1. Open Supabase SQL Editor (dashboard → SQL Editor → New Query)
2. Copy contents of `apps/database/migrations/create_rpc_function_find_similar_products.sql`
3. Paste and click "Run"
4. Verify functions were created:
   ```sql
   SELECT proname FROM pg_proc WHERE proname IN (
     'find_similar_products',
     'match_products_by_image_embedding',
     'match_products_multimodal',
     'get_product_statistics'
   );
   ```
   Should return 4 rows.

5. Test the function with a dummy embedding:
   ```sql
   SELECT * FROM find_similar_products(
     ARRAY[0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0]::vector(384),
     0.7,
     5,
     'Thai Watsadu'
   );
   ```

**Verification:**
```bash
# Check if RPC functions exist
python3 apps/database/verify_rpc_functions.py

# Resume hybrid matching (should be fast now)
python3 apps/database/batch_hybrid_matcher.py --mode hybrid-llm --resume --verbose
```

**Performance Impact:**
- Before (broken): Timeout (>60 seconds, fails)
- After (fixed): Fast query (5-10 seconds, succeeds)
- **100x+ performance improvement** using pgvector native operators

**Common Mistakes:**
- Running only the main schema file (`supabase_schema.sql`) but not the migration file
- Forgetting to verify RPC functions were created
- Trying to use vector search without pgvector extension installed

## Performance Optimization

### Embedding Cache

Embeddings are cached to avoid regeneration:
- Cache location: `apps/.cache/embeddings/`
- Clear cache: `rm -rf apps/.cache/embeddings/`

### Batch Processing

For better performance, process products in batches:
- Default batch size: 100 products
- Adjust in `database_config.py`: `DB_INSERT_BATCH_SIZE`

### Vector Index Tuning

HNSW index parameters (in schema):
- `m=16` - Connections per layer (higher = better recall, more memory)
- `ef_construction=64` - Build quality (higher = better index, slower build)

For better search quality (at cost of storage):
```sql
CREATE INDEX ... USING hnsw (combined_embedding vector_cosine_ops)
WITH (m = 32, ef_construction = 128);
```

## Cost Analysis

### Free Tier Limits (Supabase)

- Database: 500MB
- Rows: Unlimited
- API requests: Unlimited

### Expected Usage

- Products table: ~50MB (11k products with embeddings)
- Embedding cache: ~100MB (local, not in database)
- API requests: ~1000/day (typical usage)

### Cost Estimates

**Embedding Generation (One-time):**
- Local CPU: Free, ~10 minutes
- Local GPU: Free, ~2-3 minutes

**Vector Search (Ongoing):**
- Supabase queries: Free (within limits)
- No per-query costs

**LLM Validation (Optional):**
- Gemini Flash via OpenRouter: ~$0.50-$2.00 per full matching run
- Reduced by 80% with vector pre-filtering

## Next Steps

1. **Verify Setup:**
   ```bash
   python3 apps/database/supabase_client.py
   ```

2. **Run Test Query:**
   ```bash
   python3 apps/database/vector_search.py --query "คีม" --limit 5
   ```

3. **Ingest Products:**
   ```bash
   python3 apps/database/product_ingestion.py --dry-run
   python3 apps/database/product_ingestion.py --verbose
   ```

4. **Test Hybrid Matching:**
   ```bash
   python3 apps/database/hybrid_matcher.py --product-key "thaiwatsadu_12345" --verbose
   ```

5. **Measure Accuracy:**
   - Run baseline fuzzy matching
   - Run hybrid matching
   - Compare F1-scores

## Additional Resources

- [Supabase Documentation](https://supabase.com/docs)
- [pgvector Documentation](https://github.com/pgvector/pgvector)
- [sentence-transformers Documentation](https://www.sbert.net/)
- [Vector Matching Guide](VECTOR_MATCHING_GUIDE.md)

## Support

For issues or questions:
1. Check [Troubleshooting](#troubleshooting) section
2. Review logs for error details
3. Open an issue in the project repository
