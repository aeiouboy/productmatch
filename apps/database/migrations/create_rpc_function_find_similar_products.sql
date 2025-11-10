-- Migration: Create RPC Functions for Vector Similarity Search
-- Date: 2025-11-10
-- Purpose: Create missing RPC functions that enable optimized vector similarity search
--          using pgvector's native operators and HNSW indexes
--
-- Background:
--   The hybrid matching system requires these RPC functions to perform fast vector searches.
--   Without these functions, the system falls back to fetching ALL products and calculating
--   similarity in Python, which causes HTTP 500 timeouts on large datasets (10,000+ products).
--
-- Performance Impact:
--   Before (broken): Python fetches ALL 10,000+ products → Calculate in Python → TIMEOUT (>60s)
--   After (fixed):   pgvector native search with HNSW index → Returns top 50 → FAST (5-10s)
--   Expected improvement: 100x+ faster vector similarity search
--
-- Prerequisites:
--   1. pgvector extension must be installed: CREATE EXTENSION IF NOT EXISTS vector;
--   2. products table must exist with combined_embedding, image_embedding columns
--   3. HNSW indexes must be created (see main supabase_schema.sql)
--
-- Verification:
--   Run this query after migration:
--     SELECT proname FROM pg_proc WHERE proname IN (
--       'find_similar_products',
--       'match_products_by_image_embedding',
--       'match_products_multimodal',
--       'get_product_statistics'
--     );
--   Should return 4 rows.
--
-- Test Query:
--   SELECT * FROM find_similar_products(
--     ARRAY[0,0,0,...]::vector(384),  -- 384 zeros for text embedding
--     0.7,                             -- match_threshold
--     5,                               -- match_count
--     'Thai Watsadu'                   -- excluded_retailer
--   );

-- ============================================================================
-- RPC Function 1: find_similar_products
-- ============================================================================
-- Purpose: Find similar products by text embedding (combined: name + brand + model + category)
-- Used by: vector_search.py, batch_hybrid_matcher.py, hybrid_matcher.py
-- Performance: Uses pgvector <=> operator with HNSW index on combined_embedding

CREATE OR REPLACE FUNCTION find_similar_products(
    query_embedding vector(384),
    match_threshold float DEFAULT 0.7,
    match_count int DEFAULT 10,
    excluded_retailer text DEFAULT NULL
)
RETURNS TABLE (
    product_key text,
    retailer text,
    name text,
    brand text,
    model text,
    category text,
    similarity float
) AS $$
BEGIN
    RETURN QUERY
    SELECT
        p.product_key,
        p.retailer,
        p.name,
        p.brand,
        p.model,
        p.category,
        1 - (p.combined_embedding <=> query_embedding) AS similarity
    FROM products p
    WHERE
        (excluded_retailer IS NULL OR p.retailer != excluded_retailer)
        AND p.combined_embedding IS NOT NULL
        AND 1 - (p.combined_embedding <=> query_embedding) >= match_threshold
    ORDER BY p.combined_embedding <=> query_embedding
    LIMIT match_count;
END;
$$ LANGUAGE plpgsql;

COMMENT ON FUNCTION find_similar_products IS 'Find similar products by text embedding using pgvector cosine similarity. Returns top N matches above threshold, excluding specified retailer.';

-- ============================================================================
-- RPC Function 2: match_products_by_image_embedding
-- ============================================================================
-- Purpose: Find similar products by image embedding (CLIP ViT-B/32)
-- Used by: vector_search.py (when --image-url provided)
-- Performance: Uses pgvector <=> operator with HNSW index on image_embedding

CREATE OR REPLACE FUNCTION match_products_by_image_embedding(
    query_embedding vector(512),
    match_threshold float DEFAULT 0.7,
    match_count int DEFAULT 10,
    excluded_retailer text DEFAULT NULL
)
RETURNS TABLE (
    product_key text,
    retailer text,
    name text,
    brand text,
    model text,
    category text,
    similarity float
) AS $$
BEGIN
    RETURN QUERY
    SELECT
        p.product_key,
        p.retailer,
        p.name,
        p.brand,
        p.model,
        p.category,
        1 - (p.image_embedding <=> query_embedding) AS similarity
    FROM products p
    WHERE
        (excluded_retailer IS NULL OR p.retailer != excluded_retailer)
        AND p.image_embedding IS NOT NULL
        AND 1 - (p.image_embedding <=> query_embedding) >= match_threshold
    ORDER BY p.image_embedding <=> query_embedding
    LIMIT match_count;
END;
$$ LANGUAGE plpgsql;

COMMENT ON FUNCTION match_products_by_image_embedding IS 'Find similar products by CLIP image embedding using pgvector cosine similarity. Returns top N matches above threshold, excluding specified retailer.';

-- ============================================================================
-- RPC Function 3: match_products_multimodal
-- ============================================================================
-- Purpose: Find similar products using multi-modal embeddings (text + image)
-- Used by: vector_search.py (when --multimodal flag provided), hybrid_matcher.py
-- Performance: Uses weighted combination of text and image similarity scores

CREATE OR REPLACE FUNCTION match_products_multimodal(
    text_embedding vector(384),
    image_embedding vector(512),
    text_weight float DEFAULT 0.5,
    image_weight float DEFAULT 0.5,
    match_threshold float DEFAULT 0.7,
    match_count int DEFAULT 10,
    excluded_retailer text DEFAULT NULL
)
RETURNS TABLE (
    product_key text,
    retailer text,
    name text,
    brand text,
    model text,
    category text,
    text_similarity float,
    image_similarity float,
    combined_score float
) AS $$
BEGIN
    RETURN QUERY
    SELECT
        p.product_key,
        p.retailer,
        p.name,
        p.brand,
        p.model,
        p.category,
        1 - (p.combined_embedding <=> text_embedding) AS text_similarity,
        1 - (p.image_embedding <=> image_embedding) AS image_similarity,
        (1 - (p.combined_embedding <=> text_embedding)) * text_weight +
        (1 - (p.image_embedding <=> image_embedding)) * image_weight AS combined_score
    FROM products p
    WHERE
        (excluded_retailer IS NULL OR p.retailer != excluded_retailer)
        AND p.combined_embedding IS NOT NULL
        AND p.image_embedding IS NOT NULL
        AND ((1 - (p.combined_embedding <=> text_embedding)) * text_weight +
             (1 - (p.image_embedding <=> image_embedding)) * image_weight) >= match_threshold
    ORDER BY combined_score DESC
    LIMIT match_count;
END;
$$ LANGUAGE plpgsql;

COMMENT ON FUNCTION match_products_multimodal IS 'Find similar products using weighted combination of text and image embeddings. Returns top N matches above threshold with separate similarity scores.';

-- ============================================================================
-- RPC Function 4: get_product_statistics
-- ============================================================================
-- Purpose: Get database statistics for monitoring and debugging
-- Used by: supabase_client.py get_statistics() method
-- Performance: Single aggregation query on products table

CREATE OR REPLACE FUNCTION get_product_statistics()
RETURNS TABLE (
    total_products bigint,
    products_with_embeddings bigint,
    products_with_image_embeddings bigint,
    retailers_count bigint,
    avg_price numeric
) AS $$
BEGIN
    RETURN QUERY
    SELECT
        COUNT(*) AS total_products,
        COUNT(*) FILTER (WHERE combined_embedding IS NOT NULL) AS products_with_embeddings,
        COUNT(*) FILTER (WHERE image_embedding IS NOT NULL) AS products_with_image_embeddings,
        COUNT(DISTINCT retailer) AS retailers_count,
        AVG(current_price) AS avg_price
    FROM products;
END;
$$ LANGUAGE plpgsql;

COMMENT ON FUNCTION get_product_statistics IS 'Get product database statistics including embedding coverage and retailer counts. Used for monitoring and debugging.';

-- ============================================================================
-- Verification Query
-- ============================================================================
-- Run this to verify all functions were created successfully

SELECT
    proname AS function_name,
    pg_get_function_arguments(oid) AS arguments,
    pg_get_function_result(oid) AS return_type
FROM pg_proc
WHERE proname IN (
    'find_similar_products',
    'match_products_by_image_embedding',
    'match_products_multimodal',
    'get_product_statistics'
)
ORDER BY proname;

-- Expected output: 4 rows showing all function signatures
