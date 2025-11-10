# End-to-End Product Matching Flow

This document explains the complete end-to-end flow of how product matching works in this system, from data ingestion to final match results.

## Table of Contents

1. [Overview: 3 Matching Modes](#overview-3-matching-modes)
2. [Mode 1: Fuzzy Matching (Baseline)](#mode-1-fuzzy-matching-baseline)
3. [Mode 2: Hybrid Matching (Vector + Fuzzy)](#mode-2-hybrid-matching-vector--fuzzy)
4. [Mode 3: Hybrid + LLM Validation](#mode-3-hybrid--llm-validation)
5. [Batch Processing Workflow](#batch-processing-workflow)
6. [Technical Details](#technical-details)
7. [Data Flow Diagram](#data-flow-diagram)
8. [Performance Comparison](#performance-comparison)

---

## Overview: 3 Matching Modes

This system supports **3 different matching approaches**, each building on the previous:

1. **Fuzzy Matching** (Baseline) - Text similarity only
2. **Hybrid Matching** (Vector + Fuzzy) - Semantic + Text similarity
3. **Hybrid + LLM** (Full AI) - Semantic + Text + AI validation

---

## Mode 1: Fuzzy Matching (Baseline)

### Flow

```
Thai Watsadu Product
         ↓
Load 11,007 products from JSON files
         ↓
For each Thai Watsadu product:
    Compare with ALL competitor products
         ↓
Calculate weighted similarity:
    - Name: 40%
    - Description: 30%
    - Category: 20%
    - Brand: 10%
         ↓
Filter by threshold (e.g., >70%)
         ↓
Return top matches per product
```

### Usage

```bash
# Basic fuzzy matching
python3 apps/product_matcher.py --threshold 70 --verbose

# Via workflow script
./scripts/run_workflow.sh --mode fuzzy --threshold 70 --verbose
```

### Strengths

- ✓ Fast (pure Python, no ML)
- ✓ Works offline (no API calls)
- ✓ Good for exact/similar product names

### Weaknesses

- ✗ Low F1-score: **23.95%**
- ✗ Misses semantic matches ("คีม" vs "pliers")
- ✗ Sensitive to typos/word order
- ✗ Can't handle synonyms

### Output Format

```json
{
  "source_product_key": "thaiwatsadu_12345",
  "matches": [
    {
      "product_key": "homepro_67890",
      "similarity_score": 85.5,
      "retailer": "HomePro",
      "name": "คีมล๊อค SOLO 10 นิ้ว"
    }
  ]
}
```

---

## Mode 2: Hybrid Matching (Vector + Fuzzy)

### Flow

```
STEP 1: DATA PREPARATION (One-time setup)
├─ Load 11,007 products from JSON
├─ Remove 1,024 duplicates → 9,983 unique products
├─ Generate embeddings per product:
│  ├─ name_embedding (product name) - 384D
│  ├─ description_embedding (full description) - 384D
│  ├─ combined_embedding (name + brand + model + category) - 384D
│  └─ image_embedding (CLIP visual features) - 512D (optional)
├─ Store in Supabase with pgvector
└─ Create HNSW indexes for fast search

STEP 2: MATCHING (Per query product)
├─ [A] Vector Search (Fast Pre-filter)
│   ├─ Get source product from database
│   ├─ Use combined_embedding for query
│   ├─ Call RPC function: find_similar_products()
│   │   • Uses pgvector <=> operator for cosine distance
│   │   • HNSW index for fast approximate search
│   │   • Returns top 50 candidates in 10-50ms
│   ├─ Filter by threshold (e.g., similarity >0.7)
│   └─ Fallback: Python calculation if RPC unavailable (slow!)
│        ↓
├─ [B] Fuzzy Matching (Detailed Scoring)
│   ├─ For each of 50 candidates:
│   ├─ Calculate weighted field similarity:
│   │   - Name: 25%
│   │   - Brand: 20%
│   │   - Model: 20%
│   │   - Dimensions: 12%
│   │   - Category: 8%
│   │   - Description: 5%
│   │   - Material: 5%
│   │   - Color: 5%
│   └─ Get fuzzy_score (0-100)
│        ↓
├─ [C] Hybrid Scoring
│   ├─ Combine scores with weights:
│   │   - Vector: 40% × (vector_similarity × 100)
│   │   - Fuzzy: 40% × fuzzy_score
│   │   - LLM: 20% × llm_score (if enabled)
│   └─ Get hybrid_score (0-100)
│        ↓
└─ [D] Final Filtering
    ├─ Filter by min_confidence (e.g., >50%)
    ├─ Sort by hybrid_score (descending)
    └─ Return top N matches (e.g., top 5)
```

### Usage

```bash
# Single product test
python3 apps/database/hybrid_matcher.py \
  --product-key "thaiwatsadu_12345" \
  --limit 10 \
  --verbose

# Batch processing (all 5,179 products)
python3 apps/database/batch_hybrid_matcher.py \
  --mode hybrid \
  --verbose

# Via workflow script (recommended)
./scripts/run_workflow.sh --mode hybrid --verbose

# With resume from checkpoint
./scripts/run_workflow.sh --mode hybrid --resume --verbose

# With multi-modal (text + image embeddings)
./scripts/run_workflow.sh --mode hybrid --multimodal --verbose
```

### Strengths

- ✓ **Higher accuracy**: F1 ~45-50% (target)
- ✓ **Semantic understanding**: Finds synonyms, Thai variations
- ✓ **Fast**: Vector search pre-filters (10-50ms with RPC)
- ✓ **Balanced**: Combines semantic + exact matching
- ✓ **Resumable**: Checkpoint every 200 products

### Weaknesses

- ✗ Requires embeddings (one-time setup)
- ✗ Needs Supabase database
- ✗ RPC functions required for fast search (otherwise 100x slower)
- ✗ More complex infrastructure

### Output Format

```json
{
  "thaiwatsadu_product": {
    "product_key": "thaiwatsadu_12345",
    "name": "คีมล๊อคปากตรง SOLO 10 นิ้ว",
    "retailer": "Thai Watsadu"
  },
  "matches": [
    {
      "product_key": "homepro_67890",
      "name": "คีมล๊อค SOLO 10\"",
      "retailer": "HomePro",
      "vector_similarity": 0.92,
      "fuzzy_score": 88.5,
      "hybrid_score": 90.2,
      "confidence": "high",
      "llm_score": null,
      "llm_validated": false
    }
  ]
}
```

---

## Mode 3: Hybrid + LLM Validation

### Flow

```
Same as MODE 2, plus:

STEP 3: LLM VALIDATION (For uncertain matches)
├─ Identify matches with 50-80% confidence
├─ Send to Gemini 2.5 Flash Lite via OpenRouter:
│   Prompt: "Are these two products the same?"
│   - Source: [product details]
│   - Candidate: [product details]
│   - Include images if available
├─ LLM returns score (0-100) + reasoning
├─ Cache response to avoid duplicate API calls
├─ Re-calculate hybrid score with LLM weight (20%)
└─ Final score = 40% vector + 40% fuzzy + 20% LLM
```

### Usage

```bash
# Single product with LLM
python3 apps/database/hybrid_matcher.py \
  --product-key "thaiwatsadu_12345" \
  --use-llm \
  --max-cost 5.0 \
  --verbose

# Batch processing with LLM (all 5,179 products)
python3 apps/database/batch_hybrid_matcher.py \
  --mode hybrid-llm \
  --use-llm \
  --verbose

# Via workflow script (recommended)
./scripts/run_workflow.sh --mode hybrid-llm --verbose

# With resume and max cost limit
./scripts/run_workflow.sh --mode hybrid-llm --resume --max-cost 10.0 --verbose
```

### Strengths

- ✓ **Highest accuracy**: F1 ~50-55% (target)
- ✓ **Intelligent validation**: LLM catches edge cases
- ✓ **Explains decisions**: LLM provides reasoning
- ✓ **Cached responses**: Reduces duplicate API calls
- ✓ **Cost control**: Max cost limit configurable

### Weaknesses

- ✗ **Costs money**: ~$0.01-0.05 per product
- ✗ **Slower**: +500ms per LLM call
- ✗ **Needs API**: Requires OpenRouter API key

---

## Batch Processing Workflow

### Complete Workflow Script

The `run_workflow.sh` script orchestrates the entire end-to-end flow:

```bash
./scripts/run_workflow.sh [OPTIONS]
```

**Workflow Steps:**
1. **Pre-flight Checks** - Verify dependencies, database, API keys
2. **Product Matching** - Generate matches (fuzzy/hybrid/hybrid-llm)
3. **Match Validation** - Compare against ground truth (test_awnser_supabase.json)
4. **Retailer Analysis** - Calculate per-retailer F1 scores
5. **HTML Report** - Generate visual comparison report

### Resume Feature

Batch hybrid matching supports **automatic checkpointing**:

```bash
# Start batch processing
./scripts/run_workflow.sh --mode hybrid-llm --verbose

# If interrupted (Ctrl+C, error, timeout), resume from checkpoint
./scripts/run_workflow.sh --mode hybrid-llm --resume --verbose
```

**Checkpoint Details:**
- Saved every 200 products (configurable in `database_config.py`)
- Location: `apps/output/.matching_state/`
- Format: `.matching_state_hybrid_YYYY-MM-DDTHH-MM-SS.json`
- Contains: Progress, processed product IDs, partial results

### Performance Optimizations

**Parallel Processing:**
- 2 parallel workers by default (configurable: `BATCH_PARALLEL_WORKERS`)
- Each worker: Own model instance, database connection
- Trade-off: More workers = faster but higher memory (~1.5GB per worker)

**Smart Checkpointing:**
- Checkpoint interval: 200 products (reduced from 10 to minimize I/O)
- State file size: ~76MB per checkpoint
- Resume from last successful checkpoint

**Incremental Processing:**
- Content hashing to detect changed products
- Skip unchanged products on re-runs
- 5-10x speedup for incremental updates

---

## Technical Details

### 1. Embedding Generation

```python
# Example: Product text → 384D vector
product_text = "คีมล๊อคปากตรง SOLO 10 นิ้ว"
         ↓
model = SentenceTransformer("paraphrase-multilingual-MiniLM-L12-v2")
         ↓
embedding = model.encode(product_text)
# Result: [0.123, -0.456, 0.789, ..., 0.234]  (384 numbers)
```

**Four embeddings per product:**
- `name_embedding` - Product name only (384 dimensions)
- `description_embedding` - Full description (384 dimensions)
- `combined_embedding` - name + brand + model + category (384 dimensions) - **Used for matching**
- `image_embedding` - CLIP visual embedding (512 dimensions, optional)

### 2. Vector Similarity Calculation

**RPC Function (Fast - Recommended):**
```sql
-- Created in Supabase: apps/database/migrations/create_rpc_function_find_similar_products.sql
CREATE OR REPLACE FUNCTION find_similar_products(
    query_embedding vector(384),
    match_threshold float DEFAULT 0.7,
    match_count int DEFAULT 50,
    excluded_retailer text DEFAULT 'Thai Watsadu'
)
RETURNS TABLE (...)
AS $$
BEGIN
    RETURN QUERY
    SELECT
        *,
        1 - (combined_embedding <=> query_embedding) AS similarity
    FROM products
    WHERE retailer != excluded_retailer
        AND 1 - (combined_embedding <=> query_embedding) > match_threshold
    ORDER BY combined_embedding <=> query_embedding
    LIMIT match_count;
END;
$$ LANGUAGE plpgsql;
```

**Python Fallback (Slow - 100x slower):**
```python
# Cosine similarity between two vectors
similarity = dot(vec1, vec2) / (||vec1|| * ||vec2||)

# Example:
vec1 = [0.8, 0.6, ...]  # Source product
vec2 = [0.7, 0.5, ...]  # Candidate product
similarity = 0.92  # 92% similar
```

**Range**: 0.0 (completely different) to 1.0 (identical)

**Performance:**
- **With RPC**: 10-50ms for 50 candidates
- **Without RPC**: 1,000-5,000ms (fetches ALL 10,000+ products → timeout)

### 3. Fuzzy Matching Score

Weighted combination of field similarities:

```python
fuzzy_score = (
    name_similarity * 25% +
    brand_similarity * 20% +
    model_similarity * 20% +
    dimensions_similarity * 12% +
    category_similarity * 8% +
    description_similarity * 5% +
    material_similarity * 5% +
    color_similarity * 5%
)
```

**Range**: 0-100

### 4. Hybrid Score Formula

```python
hybrid_score = (
    vector_similarity * 100 * 0.4 +  # 40% weight
    fuzzy_score * 0.4 +               # 40% weight
    llm_score * 0.2                   # 20% weight (optional)
)

# Example:
= (0.92 * 100 * 0.4) + (88.5 * 0.4) + (95 * 0.2)
= 36.8 + 35.4 + 19.0
= 91.2 (final score)
```

**Range**: 0-100

**Configurable Weights** (in `apps/database/database_config.py`):
```python
HYBRID_VECTOR_WEIGHT = 0.4   # Vector similarity weight
HYBRID_FUZZY_WEIGHT = 0.4    # Fuzzy matching weight
HYBRID_LLM_WEIGHT = 0.2      # LLM validation weight
```

### 5. Multi-modal Matching

Combines text and image embeddings:

```python
# Multi-modal similarity
text_similarity = cosine_similarity(text_emb_1, text_emb_2)
image_similarity = cosine_similarity(image_emb_1, image_emb_2)

multimodal_similarity = (
    text_similarity * TEXT_WEIGHT +      # Default: 0.6
    image_similarity * IMAGE_WEIGHT      # Default: 0.4
)
```

**Configuration:**
```python
MULTIMODAL_TEXT_WEIGHT = 0.6          # Text embedding weight
MULTIMODAL_IMAGE_WEIGHT = 0.4         # Image embedding weight
MULTIMODAL_FALLBACK_TO_TEXT = True    # Use text-only if image missing
```

---

## Data Flow Diagram

### Offline: Data Preparation (One-time)

```
┌─────────────────────────────────────────────────────────────┐
│ OFFLINE: Data Preparation (One-time)                        │
├─────────────────────────────────────────────────────────────┤
│                                                              │
│  JSON Files (11,007 products)                               │
│  ├─ thaiwatsadu_products.json (5,179)                      │
│  ├─ homepro_products.json (3,743)                          │
│  ├─ dohome_products.json (1,441)                           │
│  ├─ boonthavorn_products.json (244)                        │
│  ├─ globalhouse_products.json (264)                        │
│  └─ megahome_products.json (136)                           │
│       ↓                                                      │
│  product_ingestion.py                                       │
│       ↓                                                      │
│  [1] Load & deduplicate → 9,983 unique products            │
│      - Deduplication by (product_key, name) tuple          │
│      - 1,024 duplicates removed                            │
│       ↓                                                      │
│  [2] Generate embeddings                                    │
│      - Text embeddings: 100% (9,983/9,983)                 │
│      - Image embeddings: ~50-70% (some 403 errors)         │
│      - Model: paraphrase-multilingual-MiniLM-L12-v2        │
│      - CLIP: openai/clip-vit-base-patch32                  │
│      - Batch processing: 32 products/batch (text)          │
│      - Batch processing: 16 products/batch (images)        │
│       ↓                                                      │
│  [3] Insert to Supabase with vectors                       │
│      - Service role key for RLS bypass                      │
│      - Upsert on conflict (product_key)                    │
│      - Sanitize numeric fields (None vs "")                │
│       ↓                                                      │
│  [4] Create RPC functions for fast search                  │
│      - find_similar_products() - Main search function      │
│      - get_product_statistics() - Database stats           │
│      - Uses pgvector <=> operator with HNSW index          │
│       ↓                                                      │
│  Supabase Database (PostgreSQL + pgvector)                 │
│  ├─ products table (9,983 rows)                            │
│  ├─ name_embedding (vector(384))                           │
│  ├─ description_embedding (vector(384))                    │
│  ├─ combined_embedding (vector(384))                       │
│  ├─ image_embedding (vector(512), optional)                │
│  └─ HNSW indexes for fast similarity search                │
│                                                              │
└─────────────────────────────────────────────────────────────┘
```

### Online: Batch Product Matching

```
┌─────────────────────────────────────────────────────────────┐
│ ONLINE: Batch Product Matching (5,179 Thai Watsadu products)│
├─────────────────────────────────────────────────────────────┤
│                                                              │
│  workflow script: ./scripts/run_workflow.sh                 │
│       ↓                                                      │
│  ┌──────────────────────────────────────────────────────┐  │
│  │ STEP 1: Pre-flight Checks                            │  │
│  ├──────────────────────────────────────────────────────┤  │
│  │ • Verify Python 3, scripts exist                     │  │
│  │ • Check Supabase env vars (URL, anon key)            │  │
│  │ • Check OpenRouter API key (if hybrid-llm)           │  │
│  │ • Test database connection                            │  │
│  │ • Verify test_awnser_supabase.json exists            │  │
│  │ • Create output directory                             │  │
│  └──────────────────────────────────────────────────────┘  │
│       ↓                                                      │
│  ┌──────────────────────────────────────────────────────┐  │
│  │ STEP 2: Batch Product Matching                       │  │
│  ├──────────────────────────────────────────────────────┤  │
│  │ batch_hybrid_matcher.py --mode [fuzzy|hybrid|hybrid-llm]│
│  │                                                       │  │
│  │ Load Thai Watsadu products (5,179)                   │  │
│  │       ↓                                               │  │
│  │ Check for existing checkpoint (if --resume)          │  │
│  │       ↓                                               │  │
│  │ Initialize parallel workers (default: 2)             │  │
│  │ ├─ Worker 1: HybridMatcher instance                  │  │
│  │ └─ Worker 2: HybridMatcher instance                  │  │
│  │       ↓                                               │  │
│  │ For each product (parallel):                         │  │
│  │   ├─ Skip if already processed (from checkpoint)     │  │
│  │   ├─ [A] Vector Search (RPC: find_similar_products)  │  │
│  │   │     - Query: Top 50 candidates via pgvector      │  │
│  │   │     - Speed: 10-50ms (with RPC)                  │  │
│  │   │     - Fallback: Python calculation (slow!)       │  │
│  │   │                                                   │  │
│  │   ├─ [B] Fuzzy Matching (50 candidates)              │  │
│  │   │     - Weighted field similarities                │  │
│  │   │     - Speed: 50-100ms                            │  │
│  │   │                                                   │  │
│  │   ├─ [C] Hybrid Scoring                              │  │
│  │   │     - Combine: 40% vector + 40% fuzzy            │  │
│  │   │     - Speed: 1-5ms                               │  │
│  │   │                                                   │  │
│  │   ├─ [D] LLM Validation (if hybrid-llm mode)         │  │
│  │   │     - Filter: 50% < score < 80% confidence       │  │
│  │   │     - Call Gemini via OpenRouter                 │  │
│  │   │     - Cache responses to avoid duplicates        │  │
│  │   │     - Re-calculate with LLM weight (20%)         │  │
│  │   │     - Speed: +500ms per call                     │  │
│  │   │                                                   │  │
│  │   └─ Save result to memory                           │  │
│  │       ↓                                               │  │
│  │ Save checkpoint every 200 products                   │  │
│  │   - Location: apps/output/.matching_state/           │  │
│  │   - Format: .matching_state_hybrid_*.json            │  │
│  │   - Size: ~76MB per checkpoint                       │  │
│  │       ↓                                               │  │
│  │ Transform to array format:                           │  │
│  │ [                                                     │  │
│  │   {                                                   │  │
│  │     "thaiwatsadu_product": {...},                    │  │
│  │     "matches": [...]                                 │  │
│  │   }                                                   │  │
│  │ ]                                                     │  │
│  │       ↓                                               │  │
│  │ Save to output file:                                 │  │
│  │   - hybrid_matches.json (mode: hybrid)               │  │
│  │   - hybrid_llm_matches.json (mode: hybrid-llm)       │  │
│  └──────────────────────────────────────────────────────┘  │
│       ↓                                                      │
│  ┌──────────────────────────────────────────────────────┐  │
│  │ STEP 3: Match Validation                             │  │
│  ├──────────────────────────────────────────────────────┤  │
│  │ compare_matches.py                                    │  │
│  │                                                       │  │
│  │ Load ground truth: test_awnser_supabase.json         │  │
│  │ Load results: hybrid_matches.json                    │  │
│  │       ↓                                               │  │
│  │ URL-verified exact matching:                         │  │
│  │   - True Positive: URL matches ground truth          │  │
│  │   - False Positive: Wrong URL or no match expected   │  │
│  │   - False Negative: Expected match not found         │  │
│  │       ↓                                               │  │
│  │ Calculate metrics:                                    │  │
│  │   - Precision = TP / (TP + FP)                       │  │
│  │   - Recall = TP / (TP + FN)                          │  │
│  │   - F1-Score = 2 * (Precision * Recall) / (P + R)   │  │
│  │       ↓                                               │  │
│  │ Save results:                                         │  │
│  │   - comparison_report.json (detailed)                │  │
│  │   - comparison_summary.txt (key metrics)             │  │
│  └──────────────────────────────────────────────────────┘  │
│       ↓                                                      │
│  ┌──────────────────────────────────────────────────────┐  │
│  │ STEP 4: Per-Retailer F1 Analysis                     │  │
│  ├──────────────────────────────────────────────────────┤  │
│  │ retailer_pattern_analysis.py                          │  │
│  │                                                       │  │
│  │ Calculate F1-score per retailer:                     │  │
│  │   - HomePro: F1 = X%                                 │  │
│  │   - DoHome: F1 = Y%                                  │  │
│  │   - Boonthavorn: F1 = Z%                             │  │
│  │   - GlobalHouse: F1 = W%                             │  │
│  │   - MegaHome: F1 = V%                                │  │
│  │       ↓                                               │  │
│  │ Identify patterns & recommendations                  │  │
│  └──────────────────────────────────────────────────────┘  │
│       ↓                                                      │
│  ┌──────────────────────────────────────────────────────┐  │
│  │ STEP 5: HTML Report Generation                       │  │
│  ├──────────────────────────────────────────────────────┤  │
│  │ generate_html_report.py                               │  │
│  │                                                       │  │
│  │ Generate visual report:                              │  │
│  │   - Overall metrics dashboard                        │  │
│  │   - Per-retailer breakdown                           │  │
│  │   - Match examples (TP/FP/FN)                        │  │
│  │   - Interactive charts                               │  │
│  │       ↓                                               │  │
│  │ Save: product_comparison_report.html                 │  │
│  └──────────────────────────────────────────────────────┘  │
│                                                              │
└─────────────────────────────────────────────────────────────┘
```

---

## Performance Comparison

### Metrics by Mode

| Metric | Fuzzy Only | Hybrid (Vector + Fuzzy) | Hybrid + LLM |
|--------|-----------|------------------------|--------------|
| **F1-Score** | 23.95% | ~45-50% (target) | ~50-55% (target) |
| **Precision** | 18.67% | TBD | TBD |
| **Recall** | 32.64% | TBD | TBD |
| **Speed (per product)** | 2-5s | 50-200ms (with RPC) | 500-2000ms |
| **Cost** | $0 | $0 | ~$0.01-0.05 |
| **Accuracy** | Low | Medium-High | Highest |
| **Setup Complexity** | Easy | Medium | Medium |
| **Infrastructure** | JSON files only | Supabase + pgvector + RPC | Supabase + API |

### Speed Breakdown

**Fuzzy Matching:**
- Load products: ~500ms
- Compare all products: ~2-5s (sequential)
- **Total**: ~2-5s per product

**Hybrid Matching (with RPC functions):**
- Vector search: ~10-50ms (HNSW index + RPC)
- Fuzzy scoring (50 candidates): ~50-100ms
- Hybrid scoring: ~1-5ms
- **Total**: ~50-200ms per product

**Hybrid Matching (without RPC - SLOW!):**
- Vector search: ~1,000-5,000ms (fetch ALL products)
- Timeout risk: HTTP 500 errors
- **Total**: Often fails with timeout

**Hybrid + LLM:**
- Hybrid matching: ~50-200ms
- LLM validation: ~500ms per call (only for 50-80% confidence)
- **Total**: ~500-2000ms per product (varies by LLM calls needed)

### Accuracy Improvement

```
Fuzzy Only:     ████░░░░░░░░░░░░░░░░ 23.95% F1
                ↓
Hybrid:         ████████████░░░░░░░░ ~45-50% F1 (+90-110% improvement)
                ↓
Hybrid + LLM:   ██████████████░░░░░░ ~50-55% F1 (+110-130% improvement)
```

### Batch Processing Performance

**5,179 Thai Watsadu Products:**

| Mode | Time (estimated) | Cost | Checkpoints |
|------|-----------------|------|-------------|
| Fuzzy | ~3-4 hours | $0 | N/A |
| Hybrid (with RPC) | ~5-15 minutes | $0 | Every 200 products |
| Hybrid (no RPC) | ~2-4 hours | $0 | Every 200 products |
| Hybrid + LLM | ~40-120 minutes | ~$50-250 | Every 200 products |

**Optimization Settings:**
- Parallel workers: 2 (configurable)
- Checkpoint interval: 200 products
- Resume on interruption: Yes
- Incremental processing: Yes (5-10x speedup for re-runs)

---

## Configuration Files

### Key Configuration Parameters

**`apps/database/database_config.py`:**

```python
# Embedding Model
EMBEDDING_MODEL_NAME = "paraphrase-multilingual-MiniLM-L12-v2"
EMBEDDING_DIMENSION = 384
EMBEDDING_DEVICE = "cpu"  # or "cuda" for GPU, "mps" for Apple Silicon
EMBEDDING_BATCH_SIZE = 32

# Image Embedding (CLIP)
CLIP_MODEL_NAME = "openai/clip-vit-base-patch32"
IMAGE_EMBEDDING_DIMENSION = 512
IMAGE_EMBEDDING_BATCH_SIZE = 16
ENABLE_IMAGE_EMBEDDINGS = True
IMAGE_EMBEDDING_FALLBACK_MODE = "best_effort"  # skip, cache_only, best_effort

# Vector Search
VECTOR_SIMILARITY_THRESHOLD = 0.7  # 0.0-1.0
VECTOR_SEARCH_LIMIT = 50           # Top N candidates

# Hybrid Scoring
HYBRID_VECTOR_WEIGHT = 0.4   # Vector similarity weight
HYBRID_FUZZY_WEIGHT = 0.4    # Fuzzy matching weight
HYBRID_LLM_WEIGHT = 0.2      # LLM validation weight
MINIMUM_CONFIDENCE_THRESHOLD = 50.0  # 0-100

# Multi-modal (Image + Text)
MULTIMODAL_TEXT_WEIGHT = 0.5     # Text embedding weight
MULTIMODAL_IMAGE_WEIGHT = 0.5    # Image embedding weight
MULTIMODAL_FALLBACK_TO_TEXT = True

# LLM Validation
LLM_MIN_CONFIDENCE = 0.5  # Trigger LLM for scores 50-80%
LLM_MAX_CONFIDENCE = 0.8

# Batch Processing
BATCH_PARALLEL_WORKERS = 2       # Parallel workers (balance: speed vs memory)
BATCH_CHECKPOINT_INTERVAL = 200  # Save every N products
ENABLE_INCREMENTAL_PROCESSING = True  # Skip unchanged products
```

**LLM Configuration** (`apps/llm_config.py`):

```python
# OpenRouter Configuration
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY")
OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"

# Model Selection
DEFAULT_LLM_MODEL = "google/gemini-2.5-flash-lite"  # Fast, cheap
# Alternative: "google/gemini-pro" for higher quality

# Response Caching
ENABLE_LLM_CACHE = True
LLM_CACHE_DIR = "apps/.cache/llm_responses"
```

---

## Current System Status

### ✅ Completed

- **Data Ingestion**: 9,983 products ingested to Supabase
- **Text Embeddings**: 100% coverage (9,983/9,983)
- **Image Embeddings**: ~50-70% coverage (partial due to 403 errors)
- **Vector Indexes**: HNSW indexes created for fast search
- **RPC Functions**: find_similar_products() for fast pgvector search
- **Database Schema**: Products table with pgvector support
- **Deduplication**: 1,024 duplicates removed
- **Batch Processing**: Resumable workflow with checkpoints
- **LLM Integration**: Gemini 2.5 Flash Lite via OpenRouter
- **Multi-modal Support**: Text + Image embeddings (CLIP)

### 📊 Retailer Breakdown

| Retailer | Products | Percentage |
|----------|----------|------------|
| Thai Watsadu | 5,179 | 51.9% |
| HomePro | 2,996 | 30.0% |
| Do Home | 1,234 | 12.4% |
| Boonthavorn | 234 | 2.3% |
| Global House | 207 | 2.1% |
| Mega Home | 133 | 1.3% |
| **Total** | **9,983** | **100%** |

### ⚠️ Known Issues

1. **RPC Functions Missing**: Without `find_similar_products()` RPC, vector search is 100x slower
   - **Impact**: Timeouts (HTTP 500), falls back to Python calculation
   - **Fix**: Run migration script (see SUPABASE_SETUP.md)
   - **Status**: Optional but highly recommended

2. **Image Embedding Coverage**: Only 50-70% due to 403 errors
   - **Impact**: Multi-modal matching less effective
   - **Fix**: Implement better rate limiting, retry logic
   - **Status**: Non-critical, text-only matching still works

3. **LLM Mode Flag**: Requires BOTH `--mode hybrid-llm` AND `--use-llm` flags
   - **Impact**: Confusing UX, easy to forget --use-llm
   - **Fix**: Make --mode hybrid-llm auto-enable LLM
   - **Status**: Known limitation

### ⏭️ Next Steps

1. **Create RPC functions** for fast vector search (see apps/docs/SUPABASE_SETUP.md)
2. **Run batch hybrid matching** on all 5,179 products
3. **Evaluate F1-score** improvement vs baseline
4. **Tune configuration** based on results (weights, thresholds)
5. **Fix image embeddings** for better multi-modal coverage (optional)
6. **Implement retailer-specific algorithms** (research complete, awaiting approval)

---

## Example Usage

### 1. Run Complete Workflow

```bash
# Fuzzy matching (baseline)
./scripts/run_workflow.sh --mode fuzzy --threshold 70 --verbose

# Hybrid matching (vector + fuzzy)
./scripts/run_workflow.sh --mode hybrid --verbose

# Hybrid + LLM (highest accuracy)
./scripts/run_workflow.sh --mode hybrid-llm --verbose

# Resume from checkpoint (if interrupted)
./scripts/run_workflow.sh --mode hybrid-llm --resume --verbose

# Test with limited products first
./scripts/run_workflow.sh --mode hybrid --max-products 100 --verbose

# Multi-modal (text + image)
./scripts/run_workflow.sh --mode hybrid --multimodal --verbose
```

### 2. Single Product Testing

```bash
# Test single product (hybrid)
python3 apps/database/hybrid_matcher.py \
  --product-key "thaiwatsadu_12345" \
  --limit 10 \
  --verbose

# With LLM validation
python3 apps/database/hybrid_matcher.py \
  --product-key "thaiwatsadu_12345" \
  --use-llm \
  --max-cost 1.0 \
  --verbose

# Multi-modal (text + image)
python3 apps/database/hybrid_matcher.py \
  --product-key "thaiwatsadu_12345" \
  --multimodal \
  --text-weight 0.6 \
  --image-weight 0.4 \
  --verbose
```

### 3. Vector Search Only

```bash
# Search by product key
python3 apps/database/vector_search.py \
  --product-key "thaiwatsadu_12345" \
  --limit 10

# Search by text query
python3 apps/database/vector_search.py \
  --query "คีมล๊อคปากตรง SOLO" \
  --limit 10

# Image-based search
python3 apps/database/vector_search.py \
  --image-url "https://example.com/product.jpg" \
  --limit 10

# Multi-modal search
python3 apps/database/vector_search.py \
  --product-key "thaiwatsadu_12345" \
  --multimodal \
  --limit 10
```

### 4. Check Progress

```bash
# View current progress (during batch run)
cat apps/output/.matching_state/.matching_state_hybrid_*.json | jq '.progress'

# Check database statistics
python3 apps/database/supabase_client.py

# Verify RPC functions exist
python3 apps/database/verify_rpc_functions.py
```

---

## Troubleshooting

### Issue: Vector search timeouts (HTTP 500)

**Symptoms:**
```
ERROR: Vector search failed: {'message': 'canceling statement due to statement timeout', 'code': '57014'}
INFO: No candidates found in vector search
```

**Cause:** Missing RPC function `find_similar_products()` - system fetches ALL 10,000+ products

**Solution:**
1. Verify RPC functions: `python3 apps/database/verify_rpc_functions.py`
2. If missing, create in Supabase SQL Editor:
   - Copy: `apps/database/migrations/create_rpc_function_find_similar_products.sql`
   - Paste in Supabase dashboard → SQL Editor → New Query
   - Run query
3. Re-run matching

**Impact:** 100x speed improvement (5s → 50ms per product)

### Issue: No LLM validation happening

**Symptoms:**
- Log shows "LLM validation enabled"
- But `llm_score` is always null in results
- `llm_validated` is always false

**Cause:** Missing `--use-llm` flag (requires BOTH flags)

**Solution:**
```bash
# Wrong (LLM initialized but not used)
./scripts/run_workflow.sh --mode hybrid-llm --verbose

# Correct (LLM actually used)
./scripts/run_workflow.sh --mode hybrid-llm --use-llm --verbose
```

### Issue: Low similarity scores (all matches < 0.5)

**Possible Causes:**
- Embeddings not generated correctly
- Model not suitable for Thai language
- Products genuinely dissimilar

**Solutions:**
1. Verify embeddings exist:
   ```bash
   python3 apps/database/supabase_client.py
   ```
2. Check statistics:
   ```sql
   SELECT * FROM get_product_statistics();
   ```
3. Try different embedding model in `database_config.py`
4. Lower similarity threshold temporarily:
   ```python
   VECTOR_SIMILARITY_THRESHOLD = 0.5  # From 0.7
   ```

### Issue: High false positive rate

**Solutions:**
1. Increase thresholds:
   ```python
   MINIMUM_CONFIDENCE_THRESHOLD = 60.0  # From 50.0
   VECTOR_SIMILARITY_THRESHOLD = 0.8    # From 0.7
   ```

2. Adjust weights to favor fuzzy matching:
   ```python
   HYBRID_FUZZY_WEIGHT = 0.6  # Increase
   HYBRID_VECTOR_WEIGHT = 0.2  # Decrease
   ```

3. Enable LLM validation:
   ```bash
   ./scripts/run_workflow.sh --mode hybrid-llm --use-llm --verbose
   ```

### Issue: High false negative rate (missing matches)

**Solutions:**
1. Lower thresholds:
   ```python
   MINIMUM_CONFIDENCE_THRESHOLD = 40.0  # From 50.0
   VECTOR_SIMILARITY_THRESHOLD = 0.6    # From 0.7
   ```

2. Increase candidate count:
   ```python
   VECTOR_SEARCH_LIMIT = 100  # From 50
   ```

3. Adjust weights to favor vector matching:
   ```python
   HYBRID_VECTOR_WEIGHT = 0.6  # Increase
   HYBRID_FUZZY_WEIGHT = 0.2   # Decrease
   ```

### Issue: Slow processing (< 1 product/sec)

**Diagnosis:**
```bash
# Check if RPC functions exist
python3 apps/database/verify_rpc_functions.py

# Check for timeout errors in log
tail -f batch_matching.log | grep -i "timeout\|500"
```

**Solutions:**
1. Create RPC functions (see first issue above)
2. Reduce parallel workers:
   ```python
   BATCH_PARALLEL_WORKERS = 1  # From 2
   ```
3. Increase checkpoint interval:
   ```python
   BATCH_CHECKPOINT_INTERVAL = 500  # From 200
   ```

---

## References

- [Fuzzy Matching Baseline](../apps/product_matcher.py)
- [Hybrid Matcher Implementation](../apps/database/hybrid_matcher.py)
- [Batch Hybrid Matcher](../apps/database/batch_hybrid_matcher.py)
- [Vector Search Implementation](../apps/database/vector_search.py)
- [Workflow Orchestration Script](../scripts/run_workflow.sh)
- [Vector Matching Guide](../apps/docs/VECTOR_MATCHING_GUIDE.md)
- [Supabase Setup Guide](../apps/docs/SUPABASE_SETUP.md)
- [Database Configuration](../apps/database/database_config.py)
- [RPC Function Migration](../apps/database/migrations/create_rpc_function_find_similar_products.sql)
- [Sentence-BERT Paper](https://arxiv.org/abs/1908.10084)
- [pgvector Documentation](https://github.com/pgvector/pgvector)
- [CLIP Paper](https://arxiv.org/abs/2103.00020)
