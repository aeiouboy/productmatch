# Fix Hybrid Mode - Create Missing Supabase RPC Function

## Problem

The vector search is timing out because the `find_similar_products` RPC function doesn't exist in your Supabase database. The code is falling back to fetching ALL products (10,000+) which times out.

## Solution

Create the RPC function in Supabase SQL Editor.

### Step 1: Open Supabase SQL Editor

1. Go to https://supabase.com/dashboard
2. Select your project
3. Click "SQL Editor" in the left sidebar
4. Click "New Query"

### Step 2: Run This SQL

Copy and paste this into the SQL Editor and click "Run":

```sql
-- Helper function: Find similar products by vector similarity
-- Returns top N most similar products based on combined embedding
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
```

### Step 3: Verify Function Created

Run this query to verify:

```sql
SELECT proname FROM pg_proc WHERE proname = 'find_similar_products';
```

You should see one row returned.

### Step 4: Test the Function

```sql
-- Test with a dummy embedding (all zeros)
SELECT * FROM find_similar_products(
    ARRAY[0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0]::vector(384),
    0.7,
    5,
    'Thai Watsadu'
);
```

### Step 5: Restart Hybrid Matching

Once the function is created:

```bash
# Stop current process
pkill -f batch_hybrid_matcher

# Resume hybrid-llm mode
python3 apps/database/batch_hybrid_matcher.py --mode hybrid-llm --resume --verbose
```

## Expected Result

After creating the function:
- ✅ Vector search will use the RPC function (fast!)
- ✅ No more HTTP 500 timeouts
- ✅ Each product processes in 5-10 seconds (vs timing out)
- ✅ Progress will update every 200 products
- ✅ Completion in ~6-8 hours (vs infinite loop)

## Why This Works

**Before (broken):**
```
Python code → Fetch ALL 10K products → Calculate similarity in Python → TIMEOUT!
```

**After (fixed):**
```
Python code → Call RPC function → pgvector calculates in database → Returns top 50 → FAST!
```

The RPC function uses pgvector's native `<=>` operator with HNSW indexes, which is optimized for vector similarity search.
