-- Supabase pgvector Schema for Product Matching
-- Purpose: Store product master data with vector embeddings for semantic similarity search
-- Database: PostgreSQL with pgvector extension

-- Enable pgvector extension
CREATE EXTENSION IF NOT EXISTS vector;

-- Create products table with pgvector embeddings
CREATE TABLE IF NOT EXISTS products (
    -- Primary identifiers
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    product_key TEXT NOT NULL UNIQUE,
    retailer TEXT NOT NULL,

    -- Product information
    name TEXT NOT NULL,
    brand TEXT,
    model TEXT,
    sku TEXT,
    category TEXT,
    description TEXT,

    -- Physical attributes
    dimensions TEXT,
    volume TEXT,
    material TEXT,
    color TEXT,

    -- Pricing
    current_price NUMERIC,
    original_price NUMERIC,

    -- External references
    url TEXT,
    images JSONB DEFAULT '[]'::jsonb,
    scraped_at TIMESTAMP,

    -- Vector embeddings (384 dimensions - paraphrase-multilingual-MiniLM-L12-v2)
    name_embedding vector(384),
    description_embedding vector(384),
    combined_embedding vector(384),  -- name + brand + model + category

    -- Image embeddings (512 dimensions - CLIP ViT-B/32)
    image_embedding vector(512),  -- CLIP embedding of primary product image

    -- Metadata
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);

-- Create indexes for efficient querying

-- B-tree indexes for exact match and filter queries
CREATE INDEX IF NOT EXISTS idx_products_retailer ON products(retailer);
CREATE INDEX IF NOT EXISTS idx_products_brand ON products(brand);
CREATE INDEX IF NOT EXISTS idx_products_model ON products(model);
CREATE INDEX IF NOT EXISTS idx_products_category ON products(category);
CREATE INDEX IF NOT EXISTS idx_products_product_key ON products(product_key);

-- Composite indexes for common query patterns
CREATE INDEX IF NOT EXISTS idx_products_retailer_category ON products(retailer, category);
CREATE INDEX IF NOT EXISTS idx_products_brand_model ON products(brand, model);

-- Vector indexes for similarity search (HNSW algorithm)
-- HNSW (Hierarchical Navigable Small World) provides fast approximate nearest neighbor search
-- m=16: number of connections per layer (higher = better recall, more memory)
-- ef_construction=64: size of dynamic candidate list (higher = better index quality, slower build)

CREATE INDEX IF NOT EXISTS idx_products_name_embedding ON products
USING hnsw (name_embedding vector_cosine_ops)
WITH (m = 16, ef_construction = 64);

CREATE INDEX IF NOT EXISTS idx_products_description_embedding ON products
USING hnsw (description_embedding vector_cosine_ops)
WITH (m = 16, ef_construction = 64);

CREATE INDEX IF NOT EXISTS idx_products_combined_embedding ON products
USING hnsw (combined_embedding vector_cosine_ops)
WITH (m = 16, ef_construction = 64);

-- Image embedding index for visual similarity search
CREATE INDEX IF NOT EXISTS idx_products_image_embedding ON products
USING hnsw (image_embedding vector_cosine_ops)
WITH (m = 16, ef_construction = 64);

-- Create function to automatically update updated_at timestamp
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ language 'plpgsql';

-- Create trigger to auto-update updated_at
CREATE TRIGGER update_products_updated_at BEFORE UPDATE ON products
FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

-- Row Level Security (RLS) policies
-- Enable RLS for security
ALTER TABLE products ENABLE ROW LEVEL SECURITY;

-- Policy: Allow public read access (using anon key)
CREATE POLICY "Allow public read access" ON products
FOR SELECT
USING (true);

-- Policy: Allow authenticated users to insert/update (using service role key)
CREATE POLICY "Allow authenticated insert" ON products
FOR INSERT
WITH CHECK (auth.role() = 'authenticated' OR auth.role() = 'service_role');

CREATE POLICY "Allow authenticated update" ON products
FOR UPDATE
USING (auth.role() = 'authenticated' OR auth.role() = 'service_role');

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

-- Helper function: Find similar products by image embedding
-- Returns top N most similar products based on image embedding (CLIP)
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

-- Helper function: Find similar products using multi-modal embeddings (text + image)
-- Returns top N most similar products based on weighted combination of text and image similarity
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

-- Helper function: Get product statistics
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

-- Comments for documentation
COMMENT ON TABLE products IS 'Product master data with vector embeddings for semantic similarity search';
COMMENT ON COLUMN products.product_key IS 'Unique identifier: {retailer}_{sku}';
COMMENT ON COLUMN products.name_embedding IS 'Vector embedding of product name (384-dim, multilingual MiniLM)';
COMMENT ON COLUMN products.description_embedding IS 'Vector embedding of product description';
COMMENT ON COLUMN products.combined_embedding IS 'Vector embedding of name + brand + model + category for hybrid matching';
COMMENT ON COLUMN products.image_embedding IS 'CLIP vision embedding of primary product image (512-dim, ViT-B/32)';

-- Migration note for existing deployments:
-- To add image_embedding to existing products table:
-- ALTER TABLE products ADD COLUMN IF NOT EXISTS image_embedding vector(512);
-- CREATE INDEX IF NOT EXISTS idx_products_image_embedding ON products USING hnsw (image_embedding vector_cosine_ops) WITH (m = 16, ef_construction = 64);

-- Grant permissions (executed by service role)
-- GRANT SELECT ON products TO anon;
-- GRANT ALL ON products TO authenticated;
