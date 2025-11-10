## Vector-Based Product Matching Guide

This guide explains the vector-based matching strategy, how it works, and how to optimize it for your use case.

## Overview

Vector-based matching uses **semantic embeddings** to find similar products based on meaning, not just text similarity. This improves accuracy for:
- **Thai language products** with different word orders or synonyms
- **Products with variant naming** across retailers
- **Cross-category matching** where traditional fuzzy matching fails

## How It Works

### 1. Embedding Generation

Each product is converted into a 384-dimensional vector that captures its semantic meaning:

```
Product: "คีมล๊อคปากตรง SOLO 10 นิ้ว"
         ↓
Embedding Model (paraphrase-multilingual-MiniLM-L12-v2)
         ↓
Vector: [0.123, -0.456, 0.789, ..., 0.234]  (384 dimensions)
```

**Three embeddings per product:**
- `name_embedding` - Product name only
- `description_embedding` - Full description
- `combined_embedding` - name + brand + model + category (used for matching)

### 2. Similarity Search

Find similar products by comparing vector distances:

```
Query: "คีมล๊อค SOLO"
       ↓
Generate embedding
       ↓
Compare with all products using cosine similarity
       ↓
Results: Top N most similar products
```

**Distance Metrics:**
- **Cosine Similarity** - Measures angle between vectors (0-1, higher = more similar)
- **L2 Distance** - Euclidean distance (lower = more similar)

We use **cosine similarity** as it works better for normalized embeddings.

### 3. Hybrid Matching Pipeline

Combines vector search with fuzzy matching for best results:

```
Source Product
     ↓
[1] Vector Search → Top 50 candidates (fast pre-filter)
     ↓
[2] Fuzzy Matching → Score each candidate (weighted similarity)
     ↓
[3] Hybrid Scoring → Combine vector + fuzzy scores
     ↓
[4] LLM Validation (optional) → Validate uncertain matches
     ↓
Final Matches (sorted by confidence)
```

## Embedding Model Selection

### Current Model: paraphrase-multilingual-MiniLM-L12-v2

**Pros:**
- ✓ Supports Thai language (50+ languages)
- ✓ Fast inference (~40 products/second on CPU)
- ✓ Compact (384 dimensions)
- ✓ Good balance of accuracy and speed

**Specs:**
- Dimensions: 384
- Languages: 50+ (including Thai)
- Model size: ~420MB
- Training: Paraphrase mining on multilingual data

### Alternative Models

**For better Thai accuracy:**
- `sentence-transformers/paraphrase-multilingual-mpnet-base-v2`
  - 768 dimensions (more accurate, slower)
  - Better for complex products

**For faster inference:**
- `sentence-transformers/all-MiniLM-L6-v2`
  - 384 dimensions
  - English-only (not recommended for Thai)

**For production at scale:**
- `intfloat/multilingual-e5-small`
  - 384 dimensions
  - State-of-the-art multilingual performance

### Changing the Model

Edit `apps/database/database_config.py`:

```python
EMBEDDING_MODEL_NAME = "your-model-name"
EMBEDDING_DIMENSION = 384  # Update if different
```

Then regenerate embeddings:

```bash
# Clear cache
rm -rf apps/.cache/embeddings/

# Re-ingest products
python3 apps/database/product_ingestion.py --verbose
```

## Similarity Thresholds

### Vector Similarity Threshold

Controls minimum similarity for vector search candidates:

```python
VECTOR_SIMILARITY_THRESHOLD = 0.7  # 0.0 (no filter) to 1.0 (exact match)
```

**Guidelines:**
- `0.5-0.6` - Very loose (high recall, many false positives)
- `0.7-0.8` - Balanced (recommended for pre-filtering)
- `0.8-0.9` - Strict (high precision, may miss some matches)
- `0.9+` - Very strict (near-exact matches only)

### Hybrid Confidence Threshold

Controls minimum hybrid score for final matches:

```python
MINIMUM_CONFIDENCE_THRESHOLD = 50.0  # 0-100%
```

**Guidelines:**
- `40-50%` - High recall (find more matches, more false positives)
- `50-60%` - Balanced (recommended)
- `60-70%` - High precision (fewer false positives, may miss matches)
- `70%+` - Very strict (only confident matches)

## Scoring Formulas

### Vector Similarity Score

Cosine similarity between embeddings:

```python
similarity = dot(vec1, vec2) / (||vec1|| * ||vec2||)
```

Range: 0.0 (opposite) to 1.0 (identical)

### Fuzzy Matching Score

Weighted combination of field similarities:

```python
fuzzy_score = (
    name_sim * 25% +
    brand_sim * 20% +
    model_sim * 20% +
    category_sim * 8% +
    description_sim * 5% +
    dimensions_sim * 12% +
    material_sim * 5% +
    color_sim * 5%
)
```

Range: 0-100

### Hybrid Score

Combines vector and fuzzy scores:

```python
hybrid_score = (
    vector_sim * 100 * 40% +  # Vector similarity weight
    fuzzy_score * 40% +        # Fuzzy matching weight
    llm_score * 20%            # LLM validation weight (optional)
)
```

Range: 0-100

**Default Weights:**
- Vector: 40%
- Fuzzy: 40%
- LLM: 20%

### Tuning Weights

Edit `apps/database/database_config.py`:

```python
HYBRID_VECTOR_WEIGHT = 0.4   # Increase if vector search is more accurate
HYBRID_FUZZY_WEIGHT = 0.4    # Increase if fuzzy matching is more accurate
HYBRID_LLM_WEIGHT = 0.2      # Increase if LLM validation is more accurate
```

**Best Practices:**
- Weights must sum to 1.0
- Start with balanced weights (0.4, 0.4, 0.2)
- Tune based on F1-score evaluation
- Use higher vector weight for semantic-heavy matching
- Use higher fuzzy weight for exact-spec matching

## Performance Optimization

### Embedding Generation

**Speed up generation:**

1. **Use GPU** (if available):
   ```python
   EMBEDDING_DEVICE = "cuda"  # or "mps" for Apple Silicon
   ```

2. **Increase batch size**:
   ```python
   EMBEDDING_BATCH_SIZE = 64  # Default: 32
   ```

3. **Disable cache** (for one-time ingestion):
   ```python
   ENABLE_EMBEDDING_CACHE = False
   ```

**Expected Performance:**
- CPU: ~40 products/second
- GPU (CUDA): ~200 products/second
- Apple Silicon (MPS): ~100 products/second

### Vector Search

**Optimize search speed:**

1. **Adjust vector index parameters** (in schema):
   ```sql
   -- Faster search, less accuracy
   WITH (m = 8, ef_construction = 32)

   -- Slower search, better accuracy
   WITH (m = 32, ef_construction = 128)
   ```

2. **Limit candidate count**:
   ```python
   VECTOR_SEARCH_LIMIT = 30  # Default: 50
   ```

3. **Use query-time ef parameter** (if supported):
   ```sql
   SET hnsw.ef_search = 40;  -- Lower = faster, higher = more accurate
   ```

**Expected Performance:**
- Vector search: ~10-50ms per query
- Fuzzy scoring: ~1-2ms per candidate
- Total hybrid matching: ~50-200ms per product

### Batch Processing

For matching multiple products:

```python
# Sequential (slow)
for product_key in product_keys:
    matches = matcher.find_matches(product_key)

# Batch (fast)
matches = matcher.batch_find_matches(product_keys, limit_per_product=5)
```

## Accuracy Evaluation

### Metrics

**Precision:** Of predicted matches, how many are correct?
```
Precision = True Positives / (True Positives + False Positives)
```

**Recall:** Of actual matches, how many did we find?
```
Recall = True Positives / (True Positives + False Negatives)
```

**F1-Score:** Harmonic mean of precision and recall
```
F1 = 2 * (Precision * Recall) / (Precision + Recall)
```

### Baseline Comparison

| Mode | F1-Score | Precision | Recall | Notes |
|------|----------|-----------|--------|-------|
| Fuzzy Only | 23.95% | 18.67% | 32.64% | Baseline |
| Vector Only | ~40% (est.) | TBD | TBD | Semantic search |
| Hybrid (Vector + Fuzzy) | ~45-50% (target) | TBD | TBD | Best of both |
| Hybrid + LLM | ~50-55% (target) | TBD | TBD | Maximum accuracy |

### Evaluation Workflow

1. **Run baseline:**
   ```bash
   python3 apps/product_matcher.py --verbose
   ```

2. **Run hybrid matching:**
   ```bash
   python3 apps/database/hybrid_matcher.py --product-key "thaiwatsadu_12345" --verbose
   ```

3. **Compare results:**
   ```bash
   python3 apps/test_script/compare_matches.py \
     --fuzzy apps/output/product_matches.json \
     --hybrid apps/output/hybrid_matches.json \
     --ground-truth apps/test_awnser/test_awnser_core_retailers.json
   ```

4. **Analyze per-retailer:**
   - Check F1-scores for each retailer
   - Identify which retailers improved most
   - Adjust retailer-specific configurations

## Use Cases

### 1. Cross-Retailer Product Discovery

Find Thai Watsadu products sold by competitors:

```python
from database.vector_search import VectorSearch

search = VectorSearch()
matches = search.find_similar_by_product_key(
    product_key="thaiwatsadu_12345",
    limit=10,
    min_similarity=0.75,
    exclude_same_retailer=True
)
```

### 2. Category-Wide Matching

Find similar products within a category:

```python
matches = search.find_similar_by_text(
    query_text="hammer",
    filters={"category": "เครื่องมือช่าง"},
    limit=20
)
```

### 3. Price Comparison

Find matches and compare prices:

```python
from database.hybrid_matcher import HybridMatcher

matcher = HybridMatcher()
matches = matcher.find_matches(
    product_key="thaiwatsadu_12345",
    limit=5,
    min_confidence=60.0
)

for match in matches:
    source_price = source_product['current_price']
    match_price = match['current_price']
    diff = ((match_price - source_price) / source_price) * 100
    print(f"{match['retailer']}: {match_price} THB ({diff:+.1f}%)")
```

### 4. Batch Processing for Reports

Process all Thai Watsadu products:

```python
from database.supabase_client import SupabaseClient

db = SupabaseClient()
thaiwatsadu_products = db.search_products(
    filters={"retailer": "thaiwatsadu"},
    limit=1000
)

product_keys = [p['product_key'] for p in thaiwatsadu_products]

matcher = HybridMatcher()
all_matches = matcher.batch_find_matches(
    product_keys=product_keys,
    limit_per_product=5,
    min_confidence=50.0
)
```

## Troubleshooting

### Low Similarity Scores

**Symptom:** All matches have similarity < 0.5

**Possible Causes:**
1. Embeddings not generated correctly
2. Model not suitable for Thai language
3. Products are genuinely dissimilar

**Solutions:**
- Check embeddings exist: Query database and verify `combined_embedding IS NOT NULL`
- Try different embedding model (see Model Selection section)
- Lower similarity threshold temporarily to see what matches

### High False Positive Rate

**Symptom:** Many incorrect matches with high scores

**Solutions:**
1. **Increase thresholds:**
   ```python
   MINIMUM_CONFIDENCE_THRESHOLD = 60.0  # From 50.0
   VECTOR_SIMILARITY_THRESHOLD = 0.8    # From 0.7
   ```

2. **Adjust hybrid weights:**
   ```python
   HYBRID_FUZZY_WEIGHT = 0.6  # Increase fuzzy weight
   HYBRID_VECTOR_WEIGHT = 0.2  # Decrease vector weight
   ```

3. **Enable LLM validation:**
   ```bash
   python3 apps/database/hybrid_matcher.py --use-llm --verbose
   ```

### High False Negative Rate

**Symptom:** Missing many valid matches

**Solutions:**
1. **Lower thresholds:**
   ```python
   MINIMUM_CONFIDENCE_THRESHOLD = 40.0  # From 50.0
   VECTOR_SIMILARITY_THRESHOLD = 0.6    # From 0.7
   ```

2. **Increase candidate count:**
   ```python
   VECTOR_SEARCH_LIMIT = 100  # From 50
   ```

3. **Adjust hybrid weights:**
   ```python
   HYBRID_VECTOR_WEIGHT = 0.6  # Increase vector weight
   HYBRID_FUZZY_WEIGHT = 0.2   # Decrease fuzzy weight
   ```

### Slow Embedding Generation

**Solutions:**
- Use GPU: `EMBEDDING_DEVICE = "cuda"`
- Reduce batch size if out of memory
- Use smaller/faster model
- Enable caching for repeated runs

## Advanced Topics

### Custom Embedding Models

Train your own model on Thai product data:

1. Collect product pairs (similar/dissimilar)
2. Fine-tune pre-trained model:
   ```python
   from sentence_transformers import SentenceTransformer, InputExample, losses

   model = SentenceTransformer('paraphrase-multilingual-MiniLM-L12-v2')
   # Fine-tuning code here
   ```

3. Save and use custom model:
   ```python
   EMBEDDING_MODEL_NAME = "path/to/custom/model"
   ```

### Multi-Modal Matching

Combine text and image embeddings:

1. Generate image embeddings with CLIP
2. Store in separate column: `image_embedding`
3. Combine text and image scores:
   ```python
   final_score = text_score * 0.6 + image_score * 0.4
   ```

### A/B Testing

Compare different configurations:

```bash
# Config A: High vector weight
python3 apps/database/hybrid_matcher.py --config config_a.py

# Config B: High fuzzy weight
python3 apps/database/hybrid_matcher.py --config config_b.py

# Compare F1-scores
```

## Best Practices

1. **Start with defaults** - Use baseline configuration first
2. **Measure before tuning** - Run evaluation to establish baseline F1-score
3. **Tune iteratively** - Change one parameter at a time
4. **Validate on test set** - Use held-out data for validation
5. **Monitor production metrics** - Track precision/recall in real usage
6. **Cache embeddings** - Avoid regenerating embeddings unnecessarily
7. **Use batch operations** - Process multiple products at once for speed
8. **Document changes** - Keep track of configuration changes and results

## References

- [Sentence-BERT Paper](https://arxiv.org/abs/1908.10084)
- [pgvector GitHub](https://github.com/pgvector/pgvector)
- [HNSW Algorithm](https://arxiv.org/abs/1603.09320)
- [Multilingual Sentence Embeddings](https://arxiv.org/abs/2004.09813)

## Next Steps

1. Read [Supabase Setup Guide](SUPABASE_SETUP.md)
2. Ingest products to database
3. Run test queries to validate setup
4. Evaluate accuracy against baseline
5. Tune configuration for your use case
