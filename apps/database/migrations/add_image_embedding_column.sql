-- =============================================================================
-- Add image_embedding column to existing products table
-- =============================================================================
-- Purpose: Add CLIP image embeddings to enable multi-modal product matching
-- Model: openai/clip-vit-base-patch32 (512 dimensions)
-- Execute in: Supabase SQL Editor
-- Date: 2025-11-09
-- =============================================================================

-- Step 1: Add the image_embedding column (if it doesn't exist)
ALTER TABLE products
ADD COLUMN IF NOT EXISTS image_embedding vector(512);

-- Step 2: Add comment to document the column
COMMENT ON COLUMN products.image_embedding IS
'CLIP ViT-B/32 embedding (512 dimensions) of primary product image for visual similarity search';

-- Step 3: Create HNSW index for fast similarity search on image embeddings
-- Note: This will take a few minutes if you have many products
-- HNSW parameters:
--   m=16: number of connections per layer (good balance)
--   ef_construction=64: index build quality (good for 10k products)
CREATE INDEX IF NOT EXISTS idx_products_image_embedding ON products
USING hnsw (image_embedding vector_cosine_ops)
WITH (m = 16, ef_construction = 64);

-- Step 4: Verify the column was added
-- Run this to check:
SELECT
    column_name,
    data_type,
    is_nullable
FROM information_schema.columns
WHERE table_name = 'products'
    AND column_name = 'image_embedding';

-- Expected output:
-- column_name      | data_type | is_nullable
-- -----------------+-----------+------------
-- image_embedding  | USER-DEFINED | YES

-- =============================================================================
-- After running this SQL:
-- =============================================================================
-- 1. Verify the column exists (query above)
-- 2. Run product ingestion with image embeddings enabled:
--    python3 apps/database/product_ingestion.py --verbose --use-service-role
-- 3. The ingestion will now populate image_embedding for products with images
-- 4. Monitor 403 errors - new rate limits (1.0 req/s) should help
-- =============================================================================

-- Optional: Check statistics after ingestion
-- SELECT
--     COUNT(*) as total_products,
--     COUNT(image_embedding) as with_image_embedding,
--     ROUND(COUNT(image_embedding) * 100.0 / COUNT(*), 2) as coverage_pct
-- FROM products;

-- Optional: Check sample products with image embeddings
-- SELECT
--     product_key,
--     name,
--     retailer,
--     CASE
--         WHEN image_embedding IS NULL THEN 'No image embedding'
--         ELSE 'Has image embedding'
--     END as status,
--     array_length(images, 1) as image_count
-- FROM products
-- LIMIT 10;
