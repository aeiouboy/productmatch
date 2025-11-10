# Chore: Integrate Product Master Data to Supabase pgvector for Improved Matching Accuracy

## Metadata
adw_id: `655fb1ea`
prompt: `Integrated our product master: apps/product_master/boonthavorn_products.json, apps/product_master/dohome_products.json, apps/product_master/globalhouse_products.json, apps/product_master/homepro_products.json, apps/product_master/megahome_products.json, apps/product_master/thaiwatsadu_products.json to Supabase pgvector db using this connection: NEXT_PUBLIC_SUPABASE_URL=https://wdfclxxwalhazenycqhz.supabase.co NEXT_PUBLIC_SUPABASE_ANON_KEY=eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6IndkZmNseHh3YWxoYXplbnljcWh6Iiwicm9sZSI6ImFub24iLCJpYXQiOjE3NjI2NzY0ODYsImV4cCI6MjA3ODI1MjQ4Nn0.tu_mk-rXoJvt0Rm0QymDa0Kkd4uhEuLArSEsnH-MInY aim for better matching accuracy improve`

## Chore Description

This chore involves integrating all product master data (11,007 products across 6 retailers) into a Supabase PostgreSQL database with pgvector extension for vector-based semantic search. The goal is to improve product matching accuracy by:

1. **Leveraging pgvector for semantic similarity search** - Move beyond simple fuzzy string matching to semantic understanding using embeddings
2. **Enabling hybrid search** - Combine traditional text matching with vector similarity for better accuracy
3. **Centralized data storage** - Store all product data in a scalable, queryable database
4. **Multi-dimensional indexing** - Enable efficient similarity search across product names, descriptions, categories, and specifications
5. **Foundation for advanced matching** - Prepare infrastructure for LLM-enhanced matching and image-based validation

**Current State:**
- Product data stored in local JSON files (apps/product_master/*.json)
- Fuzzy matching with F1-score of 23.95% (baseline)
- Retailer-specific algorithms planned to improve to 35-40%

**Target State:**
- Product data ingested into Supabase with pgvector embeddings
- Vector similarity search enabled for semantic matching
- Hybrid matching combining fuzzy + vector + LLM
- Expected F1-score improvement to 45-55%+

**Key Requirements:**
- UTF-8 encoding for Thai language support
- Preserve all product attributes (name, brand, model, category, dimensions, images, etc.)
- Generate embeddings for searchable text fields
- Create efficient vector indexes (HNSW or IVFFlat)
- Support incremental updates and batch processing
- Cost-effective embedding generation (consider local models or cost-efficient APIs)

## Relevant Files

### Existing Files
- **apps/product_master/thaiwatsadu_products.json** - Source product catalog (5,179 products, Thai Watsadu)
- **apps/product_master/homepro_products.json** - HomePro catalog (3,743 products)
- **apps/product_master/dohome_products.json** - DoHome catalog (1,441 products)
- **apps/product_master/boonthavorn_products.json** - Boonthavorn catalog (244 products)
- **apps/product_master/globalhouse_products.json** - GlobalHouse catalog (264 products)
- **apps/product_master/megahome_products.json** - MegaHome catalog (136 products)
- **apps/matching_config.py** - Matching configuration with weights, thresholds, and retailer-specific settings
- **requirements.txt** - Python dependencies (needs Supabase client and embeddings libraries)
- **.env.sample** - Environment variable template (needs Supabase credentials)

### New Files

#### Database Setup
- **apps/database/supabase_schema.sql** - SQL schema for products table with pgvector extension
- **apps/database/supabase_setup.py** - Database initialization and index creation script

#### Data Ingestion
- **apps/database/supabase_client.py** - Supabase client wrapper with connection pooling and error handling
- **apps/database/product_ingestion.py** - Batch ingestion script to load products from JSON to Supabase
- **apps/database/embedding_generator.py** - Generate vector embeddings for products using sentence-transformers

#### Vector Search
- **apps/database/vector_search.py** - Vector similarity search implementation using pgvector
- **apps/database/hybrid_matcher.py** - Hybrid matching combining fuzzy + vector + LLM scoring

#### Configuration
- **apps/database/database_config.py** - Database configuration (connection strings, batch sizes, embedding model)

#### Testing
- **tests/unit/test_supabase_client.py** - Unit tests for Supabase client
- **tests/unit/test_embedding_generator.py** - Unit tests for embedding generation
- **tests/integration/test_vector_search.py** - Integration tests for vector search
- **tests/e2e/test_hybrid_matching.py** - E2E tests for hybrid matching pipeline

#### Documentation
- **apps/docs/SUPABASE_SETUP.md** - Setup guide for Supabase integration
- **apps/docs/VECTOR_MATCHING_GUIDE.md** - Guide for vector-based product matching

## Step by Step Tasks

### 1. Environment Setup and Dependencies
- Add Supabase credentials to `.env` file (NEXT_PUBLIC_SUPABASE_URL, NEXT_PUBLIC_SUPABASE_ANON_KEY)
- Update `requirements.txt` with required libraries:
  - `supabase>=2.0.0` - Official Supabase Python client
  - `pgvector>=0.2.0` - pgvector Python client
  - `sentence-transformers>=2.2.0` - For generating embeddings (multilingual support for Thai)
  - `psycopg2-binary>=2.9.0` - PostgreSQL adapter for direct SQL execution
- Install dependencies: `pip install -r requirements.txt`
- Verify Supabase connection using test script

### 2. Database Schema Design
- Create SQL schema file: `apps/database/supabase_schema.sql`
  - Enable pgvector extension: `CREATE EXTENSION IF NOT EXISTS vector;`
  - Design `products` table with columns:
    - `id` (UUID primary key)
    - `product_key` (TEXT, unique index)
    - `retailer` (TEXT, index)
    - `name` (TEXT)
    - `brand` (TEXT, index)
    - `model` (TEXT, index)
    - `sku` (TEXT)
    - `category` (TEXT, index)
    - `description` (TEXT)
    - `dimensions` (TEXT)
    - `volume` (TEXT)
    - `material` (TEXT)
    - `color` (TEXT)
    - `current_price` (NUMERIC)
    - `original_price` (NUMERIC)
    - `url` (TEXT)
    - `images` (JSONB array)
    - `scraped_at` (TIMESTAMP)
    - `name_embedding` (VECTOR(384)) - Multilingual MiniLM embedding
    - `description_embedding` (VECTOR(384))
    - `combined_embedding` (VECTOR(384)) - name + brand + model + category
    - `created_at` (TIMESTAMP default NOW())
    - `updated_at` (TIMESTAMP default NOW())
  - Create indexes:
    - Standard B-tree indexes on retailer, brand, model, category
    - Vector indexes (HNSW) on embeddings for fast similarity search
    - Composite indexes for common queries
- Create initialization script: `apps/database/supabase_setup.py`
  - Connect to Supabase using admin credentials
  - Execute schema.sql to create tables and indexes
  - Verify table creation and extension availability

### 3. Supabase Client Implementation
- Create `apps/database/supabase_client.py`
  - Initialize Supabase client with connection pooling
  - Implement CRUD operations:
    - `insert_products(products: List[Dict])` - Batch insert with conflict handling
    - `update_product(product_key: str, data: Dict)` - Update single product
    - `get_product(product_key: str)` - Fetch by product key
    - `search_products(filters: Dict)` - Filter-based search
    - `vector_search(embedding: List[float], limit: int)` - Vector similarity search
  - Error handling with retry logic for transient failures
  - Connection pooling for performance
  - Logging for observability
- Implement configuration: `apps/database/database_config.py`
  - Load Supabase credentials from environment
  - Define batch sizes, timeout settings
  - Embedding model configuration (paraphrase-multilingual-MiniLM-L12-v2 for Thai support)

### 4. Embedding Generation System
- Create `apps/database/embedding_generator.py`
  - Initialize sentence-transformers model: `paraphrase-multilingual-MiniLM-L12-v2`
    - Supports Thai language and 50+ other languages
    - Generates 384-dimensional embeddings
    - Fast inference (suitable for 11k products)
  - Implement embedding generation functions:
    - `generate_name_embedding(product: Dict)` - Embed product name
    - `generate_description_embedding(product: Dict)` - Embed description
    - `generate_combined_embedding(product: Dict)` - Embed concatenated key fields
      - Format: "{name} {brand} {model} {category}"
      - Weighted towards name and brand for matching accuracy
  - Batch processing for efficiency (batch_size=32)
  - Caching mechanism to avoid re-generating embeddings
  - Progress tracking with logging
- Handle Thai language encoding (UTF-8)
- Implement embedding normalization (L2 norm for cosine similarity)

### 5. Product Data Ingestion Pipeline
- Create `apps/database/product_ingestion.py`
  - Load all JSON files from `apps/product_master/`
  - For each product:
    - Validate required fields (name, retailer, product_key)
    - Generate embeddings (name, description, combined)
    - Prepare database record
  - Batch insert products to Supabase (batch_size=100)
    - Use upsert (ON CONFLICT DO UPDATE) for idempotency
    - Handle duplicate product_keys gracefully
  - Track ingestion progress:
    - Total products processed
    - Successful inserts/updates
    - Failed records with error messages
  - Generate ingestion report (summary JSON + human-readable text)
  - Implement resume functionality for interrupted ingestion
- Execute ingestion for all 11,007 products across 6 retailers
- Validate data integrity after ingestion (count, sample checks)

### 6. Vector Similarity Search Implementation
- Create `apps/database/vector_search.py`
  - Implement vector similarity functions:
    - `find_similar_products(query_embedding, limit, min_similarity)`
      - Use pgvector's `<->` operator for L2 distance
      - Convert distance to similarity score (1 / (1 + distance))
    - `find_similar_by_product_key(product_key, limit, min_similarity)`
      - Fetch product embedding from DB
      - Search for similar products using vector search
    - `find_similar_by_text(query_text, limit, min_similarity)`
      - Generate embedding for query text
      - Perform vector search
  - Filter options:
    - Exclude same retailer (for cross-retailer matching)
    - Filter by category, brand, price range
    - Combine vector similarity with structured filters
  - Return results with:
    - Product details
    - Similarity scores
    - Distance metrics
- Optimize query performance using vector indexes (HNSW)
- Add logging for query execution time and result quality

### 7. Hybrid Matching System
- Create `apps/database/hybrid_matcher.py`
  - Implement multi-stage matching pipeline:
    1. **Vector pre-filter** - Find top N candidates using vector similarity (N=50)
    2. **Fuzzy scoring** - Apply existing fuzzy matching logic from `matching_config.py`
    3. **LLM validation** (optional) - For uncertain matches (50-80% confidence)
    4. **Hybrid scoring** - Combine scores with configurable weights:
       - Vector similarity: 40%
       - Fuzzy text matching: 40%
       - LLM validation: 20% (when applicable)
  - Retailer-specific configuration:
    - Use `get_retailer_config()` from `matching_config.py`
    - Apply retailer-specific weights and thresholds
    - Maintain evidence-based optimizations (HomePro, GlobalHouse, DoHome)
  - Performance optimizations:
    - Parallel processing for batch matching
    - Caching of embeddings and LLM responses
    - Early termination for high-confidence matches
  - Output format compatible with existing `product_matches.json`
- Integrate with existing application:
  - Update `apps/product_matcher.py` to support hybrid mode
  - Add CLI flag: `--mode hybrid` (alongside fuzzy, llm)
  - Maintain backward compatibility with baseline fuzzy matching

### 8. Testing and Validation
- Create unit tests:
  - `tests/unit/test_supabase_client.py` - Test CRUD operations, connection handling
  - `tests/unit/test_embedding_generator.py` - Test embedding generation, Thai language support
  - `tests/unit/test_vector_search.py` - Test vector search logic, similarity calculations
- Create integration tests:
  - `tests/integration/test_product_ingestion.py` - Test full ingestion pipeline
  - `tests/integration/test_vector_search.py` - Test search with actual Supabase data
  - `tests/integration/test_hybrid_matcher.py` - Test multi-stage matching pipeline
- Create E2E test:
  - `tests/e2e/test_supabase_matching_pipeline.py`
    - Load sample products
    - Ingest to Supabase
    - Run hybrid matching
    - Compare results with baseline fuzzy matching
    - Validate F1-score improvement
- Run tests: `pytest tests/ -v --cov=apps/database`
- Performance benchmarking:
  - Measure embedding generation time (11k products)
  - Measure vector search latency (p50, p95, p99)
  - Measure hybrid matching throughput (products/second)

### 9. Documentation
- Create `apps/docs/SUPABASE_SETUP.md`
  - Supabase project setup instructions
  - Database schema explanation
  - Environment configuration guide
  - Troubleshooting common issues
- Create `apps/docs/VECTOR_MATCHING_GUIDE.md`
  - Embedding model selection rationale
  - Vector search algorithm explanation
  - Hybrid matching strategy
  - Performance tuning tips
  - Cost analysis (embedding generation, storage, queries)
- Update `CLAUDE.md`
  - Add Supabase integration section
  - Document new CLI commands for hybrid matching
  - Update architecture diagrams
  - Add examples of vector search usage

### 10. Accuracy Validation and Optimization
- Run baseline comparison:
  - Fuzzy-only matching (current: F1=23.95%)
  - Vector-only matching
  - Hybrid matching (fuzzy + vector)
  - Hybrid + LLM matching
- Generate comparison report:
  - F1-score, precision, recall for each mode
  - Per-retailer performance breakdown
  - Cost analysis (LLM API usage, embedding generation time)
- Iterate on hybrid scoring weights:
  - Tune vector vs fuzzy vs LLM weights
  - Optimize for target F1-score ≥45%
- Validate against test data:
  - Use `apps/test_awnser/test_awnser.json` as ground truth
  - Calculate metrics using existing comparison script
- Document improvements:
  - Update research docs in `docs/research/`
  - Create new file: `docs/research/vector_matching_results.md`

### 11. Integration with Existing Workflows
- Update `apps/product_matcher.py`:
  - Add `--database` flag to use Supabase instead of local JSON
  - Add `--mode hybrid` to enable vector + fuzzy matching
  - Maintain compatibility with existing flags (--threshold, --retailers, --verbose)
- Update `apps/llm_product_matcher.py`:
  - Integrate vector search as pre-filter before LLM
  - Reduce LLM API calls by using vector similarity for candidate selection
- Create new workflow script:
  - `apps/database/sync_products.py` - Incremental sync from JSON to Supabase
  - Run on schedule to keep database updated with latest product data
- Update ADW workflows:
  - Create slash command: `/sync-products` - Trigger product sync to Supabase
  - Document in `.claude/commands/sync-products.md`

### 12. Production Readiness
- Environment configuration:
  - Add Supabase credentials to `.env` (URL, anon key, service role key)
  - Validate credentials and permissions
  - Set up separate staging/production databases
- Monitoring and observability:
  - Add logging for all database operations
  - Track query performance metrics
  - Monitor embedding generation costs
  - Alert on ingestion failures
- Error handling:
  - Implement retry logic with exponential backoff
  - Handle rate limits gracefully
  - Graceful degradation (fallback to fuzzy if vector search fails)
- Security:
  - Use Row Level Security (RLS) policies in Supabase
  - Protect API keys in environment variables
  - Sanitize user inputs for vector search queries
- Cost optimization:
  - Cache embeddings to avoid regeneration
  - Use batch operations to reduce API calls
  - Monitor Supabase usage and set billing alerts

## Validation Commands

Execute these commands to validate the chore is complete:

### 1. Dependency Installation
```bash
pip install -r requirements.txt
python3 -c "import supabase, pgvector, sentence_transformers; print('Dependencies installed ✓')"
```

### 2. Database Schema Validation
```bash
python3 apps/database/supabase_setup.py --validate
# Should confirm: pgvector extension enabled, products table created, indexes exist
```

### 3. Product Ingestion Validation
```bash
python3 apps/database/product_ingestion.py --dry-run
# Should show ingestion plan without writing to database

python3 apps/database/product_ingestion.py --verbose
# Should ingest all 11,007 products and generate report
```

### 4. Embedding Generation Validation
```bash
python3 apps/database/embedding_generator.py --test
# Should generate embeddings for sample Thai products and verify dimensionality
```

### 5. Vector Search Validation
```bash
python3 apps/database/vector_search.py --query "คีมล๊อคปากตรง SOLO" --limit 10
# Should return 10 most similar products with similarity scores
```

### 6. Hybrid Matching Validation
```bash
python3 apps/product_matcher.py --mode hybrid --retailers HomePro --verbose
# Should run hybrid matching for HomePro and show improvement over fuzzy baseline
```

### 7. Test Suite
```bash
# Run all tests
pytest tests/ -v --cov=apps/database

# Run integration tests
pytest tests/integration/test_vector_search.py -v

# Run E2E test
pytest tests/e2e/test_supabase_matching_pipeline.py -v
```

### 8. Accuracy Comparison
```bash
# Generate comparison report
python3 apps/test_script/compare_matches.py \
  --fuzzy apps/output/product_matches.json \
  --hybrid apps/output/hybrid_matches.json \
  --ground-truth apps/test_awnser/test_awnser.json

# Should show F1-score improvement: baseline → hybrid
```

### 9. Performance Benchmark
```bash
# Measure vector search latency
python3 apps/database/vector_search.py --benchmark --queries 1000

# Should report p50, p95, p99 latencies
```

### 10. Code Quality
```bash
# Check Python syntax
python3 -m py_compile apps/database/*.py

# Run type checking (if mypy configured)
mypy apps/database/

# Run linting
flake8 apps/database/
```

### 11. Documentation Validation
```bash
# Verify documentation exists
ls -la apps/docs/SUPABASE_SETUP.md
ls -la apps/docs/VECTOR_MATCHING_GUIDE.md

# Check markdown formatting
python3 -c "import markdown; markdown.markdownFromFile('apps/docs/SUPABASE_SETUP.md')"
```

### 12. End-to-End Workflow
```bash
# Complete workflow test
./scripts/test_supabase_integration.sh

# Should:
# 1. Initialize database
# 2. Ingest products
# 3. Run vector search
# 4. Run hybrid matching
# 5. Generate accuracy report
# 6. Cleanup test data
```

## Notes

### Why Supabase + pgvector?

1. **Semantic Understanding** - Vector embeddings capture semantic meaning, not just string similarity
   - Example: "ค้อนหัวกลม" (round-head hammer) matches "ค้อนหัวโค้ง" (curved-head hammer) semantically
   - Fuzzy matching fails on Thai synonyms and different word orders

2. **Scalability** - Supabase handles millions of products efficiently
   - Current: 11k products (local JSON)
   - Future: 100k+ products with real-time updates

3. **Multi-dimensional Search** - Combine vector similarity with structured filters
   - Search by semantic similarity + brand + price range + category
   - Much more powerful than simple fuzzy string matching

4. **Cost-Effective** - pgvector is open-source, hosted on Supabase free tier
   - No per-query costs like cloud vector databases (Pinecone, Weaviate)
   - Local embedding generation using sentence-transformers (no API costs)

5. **Thai Language Support** - Multilingual models handle Thai text well
   - `paraphrase-multilingual-MiniLM-L12-v2` trained on 50+ languages including Thai
   - Better than English-only embeddings for Thai product names

### Expected Accuracy Improvement

**Current Baseline:**
- Fuzzy matching only: F1 = 23.95%
- Retailer-specific (planned): F1 = 35-40%

**With Vector + Hybrid Matching:**
- Vector-only: F1 = 40-45% (estimated)
- Hybrid (vector + fuzzy): F1 = 45-50% (estimated)
- Hybrid + LLM: F1 = 50-55%+ (estimated)

**Improvement Drivers:**
1. Semantic understanding captures product similarity beyond string matching
2. Vector search finds "near misses" that fuzzy matching misses
3. Hybrid approach combines strengths of both methods
4. Retailer-specific tuning applies to all modes

### Cost Considerations

**One-time Costs:**
- Embedding generation: ~5-10 minutes for 11k products (local GPU/CPU)
- Storage: ~50MB for embeddings (384 dims × 4 bytes × 11k × 3 embeddings/product)

**Ongoing Costs:**
- Vector search queries: Free (Supabase free tier: 500MB database, unlimited queries)
- Incremental updates: Minimal (only new/changed products)
- LLM validation: ~$0.50-$2.00 per full matching run (Gemini Flash via OpenRouter)

**Optimization Strategies:**
- Cache embeddings to avoid regeneration
- Use batch operations for ingestion
- Pre-filter with vector search before LLM (reduces LLM calls by 80%)
- Monitor Supabase usage and upgrade if needed

### Security Best Practices

1. **Row Level Security (RLS)** - Enable RLS policies in Supabase
   - Anon key: Read-only access to products table
   - Service role key: Admin access (ingestion, updates)
   - Never expose service role key in client-side code

2. **API Key Management** - Store keys in `.env` (never commit to git)
   - Use separate keys for staging/production
   - Rotate keys periodically

3. **Input Sanitization** - Validate and sanitize all user inputs
   - Prevent SQL injection in vector search queries
   - Validate product_key format before lookups

### Future Enhancements

1. **Real-time Updates** - Supabase realtime subscriptions for live product changes
2. **Image Embeddings** - Add CLIP embeddings for image-based matching (Phase 2)
3. **Multi-modal Search** - Combine text + image vectors for even better matching
4. **GraphQL API** - Use Supabase GraphQL for flexible querying
5. **Analytics Dashboard** - Visualize matching accuracy trends over time
