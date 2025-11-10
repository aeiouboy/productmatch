# Chore: Fix Image Embedding Insertion to Database

## Metadata
adw_id: `085ce0e7`
prompt: `Reslove: reslove the image downloaded successfully but not insert to image_embedding column`

## Chore Description
The product ingestion pipeline successfully downloads product images and generates CLIP image embeddings (as evidenced by 5,643 cached embeddings in `apps/.cache/image_embeddings/`), but these embeddings are not being inserted into the `image_embedding` column in the Supabase database. The ingestion statistics show `products_with_image_embeddings` count, but the actual database column remains NULL.

**Root Cause Analysis:**
Based on code review, the likely issue is:
1. Image embeddings are being generated correctly (`embedding_generator.py:298-331`, `image_matcher.py:61-123`)
2. Embeddings are being cached successfully (evidenced by 5,643 files in cache)
3. The `prepare_product_for_db` function correctly maps `embeddings.get("image_embedding")` to the database field (`product_ingestion.py:193`)
4. However, the database insertion may be silently failing or the column may have permission/data type issues

**Expected Behavior:**
- Image embeddings (512-dimensional CLIP vectors) should be inserted into the `image_embedding` column
- Statistics should reflect actual database state, not just cached embeddings
- The `get_product_statistics()` function should return non-zero `products_with_image_embeddings` count

## Relevant Files
Use these files to complete the chore:

- `apps/database/product_ingestion.py` - Product ingestion pipeline that generates and inserts embeddings
  - Lines 298-301: Image embedding tracking logic
  - Lines 189-194: Database product preparation with image_embedding field
  - Lines 282-287: Batch embedding generation call
  - Lines 304-316: Database insertion logic

- `apps/database/embedding_generator.py` - Embedding generation module with image support
  - Lines 298-331: `generate_image_embedding()` method
  - Lines 332-431: `generate_batch_image_embeddings()` method
  - Lines 450-525: `generate_batch_product_embeddings()` orchestration

- `apps/database/supabase_client.py` - Database client with insert operations
  - Lines 85-124: `insert_products()` method with upsert logic
  - Lines 102-106: Actual database upsert execution

- `apps/database/database_config.py` - Configuration for image embeddings
  - Lines 27-47: Image embedding configuration (CLIP model, dimension, fallback mode)
  - Line 31: `ENABLE_IMAGE_EMBEDDINGS` feature flag
  - Line 32: `IMAGE_EMBEDDING_FALLBACK_MODE` setting

- `apps/database/supabase_schema.sql` - Database schema definition
  - Line 44: `image_embedding vector(512)` column definition
  - Lines 82-84: HNSW index for image_embedding
  - Lines 242-252: Statistics function that counts image embeddings

- `apps/image_matcher.py` - CLIP image processing
  - Lines 61-123: `extract_embedding()` method with caching
  - Lines 152-236: `batch_extract_embeddings()` with error handling
  - Lines 254-287: `get_primary_image_url()` helper

### New Files
None required - this is a bug fix in existing code.

## Step by Step Tasks
IMPORTANT: Execute every step in order, top to bottom.

### 1. Diagnose Current Database State
- Query Supabase to check how many products currently have non-NULL `image_embedding` values
- Verify the `image_embedding` column exists and has correct data type (vector(512))
- Check if there are any RLS (Row Level Security) or permission issues preventing image embedding writes
- Examine recent ingestion logs for silent failures or warnings related to image embeddings

### 2. Add Diagnostic Logging to Ingestion Pipeline
- Add debug logging in `product_ingestion.py` before and after database insertion to show image embedding data
- Log the actual `image_embedding` value being prepared (first 5 values, dimension check)
- Add logging in `supabase_client.py:insert_products()` to show which fields are being upserted
- Verify that the `image_embedding` field is actually included in the upsert payload

### 3. Fix Image Embedding Data Preparation
- Review `product_ingestion.py:prepare_product_for_db()` method
- Ensure `image_embedding` is correctly mapped from embeddings dict to db_product dict
- Verify that None/empty embeddings are handled correctly (should be NULL in DB, not empty array)
- Check if image embeddings need to be converted from list to proper format for pgvector

### 4. Fix Database Insertion Logic
- Review `supabase_client.py:insert_products()` upsert logic
- Verify that vector columns are being serialized correctly for Supabase/pgvector
- Check if image_embedding needs special handling compared to text embeddings
- Ensure the upsert conflict resolution (`on_conflict="product_key"`) updates image_embedding on conflict

### 5. Add Vector Data Type Validation
- Add validation in `prepare_product_for_db()` to ensure image_embedding is correct format:
  - Should be list of 512 floats OR None
  - Should not be empty list [] (use None instead)
  - Verify dimension is exactly 512 when present
- Add conversion logic if Supabase requires specific format (e.g., stringified array)

### 6. Test Image Embedding Insertion
- Run a test ingestion with verbose logging on a small batch (5-10 products with images)
- Verify embeddings are generated correctly (check logs)
- Verify embeddings are prepared correctly for database (check debug logs)
- Query database immediately after insertion to confirm image_embedding column is populated
- Check statistics function to verify count matches

### 7. Re-ingest Products with Image Embeddings
- If fix is successful, document the re-ingestion command for full dataset
- Provide option to update only image_embedding column without regenerating text embeddings
- Update ingestion statistics to accurately reflect database state (not just cache)
- Add post-ingestion validation step to verify image embedding coverage

### 8. Update Documentation and Error Handling
- Update `apps/docs/SUPABASE_SETUP.md` with image embedding troubleshooting section
- Add clear error messages if image embedding insertion fails
- Document the expected image embedding coverage rate (based on image availability)
- Add health check command to verify image embedding insertion is working

## Validation Commands
Execute these commands to validate the chore is complete:

```bash
# 1. Check current database state (before fix)
python3 -c "
from apps.database.supabase_client import SupabaseClient
client = SupabaseClient()
# Query products with non-NULL image embeddings
response = client.client.table('products').select('product_key, retailer').not_.is_('image_embedding', 'null').limit(10).execute()
print(f'Products with image embeddings: {len(response.data)}')
if response.data:
    print('Sample products:')
    for p in response.data[:5]:
        print(f'  - {p[\"retailer\"]}: {p[\"product_key\"]}')
else:
    print('WARNING: No products have image embeddings in database!')
"

# 2. Run test ingestion on small batch with verbose logging
python3 apps/database/product_ingestion.py \
  --retailers megahome \
  --verbose \
  --dry-run

# 3. Verify image embedding coverage (after fix)
python3 -c "
from apps.database.supabase_client import SupabaseClient
client = SupabaseClient()
stats = client.client.rpc('get_product_statistics').execute()
if stats.data and len(stats.data) > 0:
    s = stats.data[0]
    total = s.get('total_products', 0)
    with_images = s.get('products_with_image_embeddings', 0)
    coverage = (with_images / total * 100) if total > 0 else 0
    print(f'Image embedding coverage: {with_images}/{total} ({coverage:.1f}%)')
    if coverage < 50:
        print('WARNING: Low image embedding coverage!')
    elif coverage > 80:
        print('SUCCESS: Good image embedding coverage')
else:
    print('ERROR: Could not get statistics')
"

# 4. Test image-based vector search (final validation)
python3 apps/database/vector_search.py \
  --image-url "https://example.com/test.jpg" \
  --limit 5 \
  --verbose

# 5. Verify cache and database consistency
python3 -c "
import os
from pathlib import Path
cache_dir = Path('apps/.cache/image_embeddings')
cache_count = len(list(cache_dir.glob('*.pkl'))) if cache_dir.exists() else 0
print(f'Cached image embeddings: {cache_count}')

from apps.database.supabase_client import SupabaseClient
client = SupabaseClient()
response = client.client.table('products').select('id', count='exact').not_.is_('image_embedding', 'null').execute()
db_count = response.count if response.count else 0
print(f'Database image embeddings: {db_count}')

if cache_count > 0 and db_count == 0:
    print('ERROR: Cache has embeddings but database does not!')
elif db_count > 0:
    print(f'SUCCESS: Database has {db_count} image embeddings')
"
```

## Notes

**Key Investigation Areas:**
1. **Data Type Serialization**: Supabase/pgvector may require specific format for vector columns (e.g., stringified array vs Python list)
2. **Permission Issues**: RLS policies may prevent anon key from writing vector columns (need service role key)
3. **Silent Failures**: Upsert may be succeeding for other fields but silently failing for image_embedding
4. **Dimension Mismatch**: Verify actual embedding dimension matches schema (512 for CLIP)

**Expected Image Embedding Coverage:**
- Based on 5,643 cached embeddings out of 11,007 products = ~51% coverage
- This is normal as not all products have images
- After fix, database should show similar coverage (50-60%)

**Fallback Mode Awareness:**
- Current `IMAGE_EMBEDDING_FALLBACK_MODE = "best_effort"` means some failures are expected
- If issues persist, try `"cache_only"` mode to use existing cached embeddings
- See `database_config.py:32-47` for mode documentation

**Performance Considerations:**
- Re-ingesting 11k products with embeddings takes ~10-15 minutes
- Consider partial re-ingestion (update only image_embedding column) to save time
- Use `--use-service-role` flag if permission issues are detected
