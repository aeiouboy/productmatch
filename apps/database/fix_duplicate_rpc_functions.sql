-- Fix Duplicate RPC Functions
-- This script identifies and removes duplicate versions of find_similar_products function

-- Step 1: List all versions of the function to see what we have
SELECT
    oid,
    proname AS function_name,
    pg_get_function_identity_arguments(oid) AS arguments,
    prosrc AS source_code_preview
FROM pg_proc
WHERE proname = 'find_similar_products'
ORDER BY oid;

-- Step 2: Drop ALL versions of the function
-- We need to specify the exact signature for each version
-- Based on the error, there are at least 2 versions:

-- Version 1: Basic 4-parameter version
DROP FUNCTION IF EXISTS public.find_similar_products(
    query_embedding vector,
    match_threshold double precision,
    match_count integer,
    excluded_retailer text
);

-- Version 2: Extended 6-parameter version with retailer arrays
DROP FUNCTION IF EXISTS public.find_similar_products(
    query_embedding vector,
    match_threshold double precision,
    match_count integer,
    excluded_retailer text,
    included_retailers text[],
    excluded_retailers text[]
);

-- Drop any other potential versions (different parameter types)
DROP FUNCTION IF EXISTS public.find_similar_products(
    vector,
    float,
    int,
    text
);

-- Step 3: Recreate the correct version
-- This is the version from the migration file that we need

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

-- Step 4: Verify the function was created correctly
SELECT
    proname AS function_name,
    pg_get_function_identity_arguments(oid) AS arguments
FROM pg_proc
WHERE proname = 'find_similar_products';

-- Expected output: Should show only ONE function with the correct signature