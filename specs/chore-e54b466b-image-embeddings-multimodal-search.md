# Chore: Add CLIP Image Embeddings and Multi-modal Search Integration

## Metadata
adw_id: `e54b466b`
prompt: `Implement: **Image Embeddings** - Add CLIP embeddings for image-based matching and **Multi-modal Search** - Combine text + image vectors for even better matching integrated with our matching system and bash script: /Users/tachongrak/Projects/productmatch/scripts/run_workflow.sh`

## Chore Description
Enhance the product matching system with CLIP-based image embeddings stored in Supabase, enabling multi-modal (text + image) vector similarity search. This implementation will:

1. **Add Image Embedding Columns** to the Supabase database schema (alongside existing text embeddings)
2. **Extend EmbeddingGenerator** to generate CLIP embeddings for product images using the existing image matcher infrastructure
3. **Integrate Image Embeddings** into the product ingestion pipeline to store both text and image vectors
4. **Implement Multi-modal Search** in VectorSearch and HybridMatcher to combine text and image similarity
5. **Update Workflow Script** to support image-based and multi-modal matching modes
6. **Add Configuration** for image embedding weights and multi-modal scoring

This builds on the existing Phase 2 image matching infrastructure (`image_matcher.py`, `image_utils.py`, `image_cache.py`) by moving CLIP embeddings into the vector database for efficient semantic search rather than just validation.

## Relevant Files

### Existing Files to Modify

- **`apps/database/supabase_schema.sql`** - Add image embedding columns (image_embedding vector(512)) to products table
- **`apps/database/database_config.py`** - Add CLIP model config, image embedding dimension (512), multi-modal weights
- **`apps/database/embedding_generator.py`** - Extend to generate CLIP image embeddings using CLIPImageMatcher
- **`apps/database/product_ingestion.py`** - Add image embedding generation and ingestion to Supabase
- **`apps/database/vector_search.py`** - Add image-based and multi-modal search methods
- **`apps/database/hybrid_matcher.py`** - Integrate multi-modal scoring (text vector + image vector + fuzzy + LLM)
- **`scripts/run_workflow.sh`** - Add `--use-image-vectors` and `--multimodal` flags for vector-based image matching
- **`apps/matching_config.py`** - Add multi-modal matching configuration (weights for text vs image embeddings)

### Existing Files to Use (No Modification)

- **`apps/image_matcher.py`** - Use CLIPImageMatcher.extract_embedding() for generating image embeddings
- **`apps/image_utils.py`** - Use image fetching/validation utilities
- **`apps/image_cache.py`** - Use embedding cache infrastructure

### New Files

None - all functionality integrated into existing modules

## Step by Step Tasks

### 1. Update Database Schema for Image Embeddings
- Add `image_embedding` column to Supabase products table (vector(512) for CLIP embeddings)
- Add index on image_embedding for efficient similarity search: `CREATE INDEX idx_products_image_embedding ON products USING ivfflat (image_embedding vector_cosine_ops)`
- Document schema changes in `apps/docs/SUPABASE_SETUP.md`
- Create migration SQL script comments in `supabase_schema.sql` for existing deployments

### 2. Extend Database Configuration
- Add CLIP model configuration to `database_config.py`:
  - `CLIP_MODEL_NAME = "openai/clip-vit-base-patch32"` (512-dim embeddings)
  - `IMAGE_EMBEDDING_DIMENSION = 512`
  - `IMAGE_EMBEDDING_BATCH_SIZE = 16` (smaller than text due to image processing overhead)
- Add multi-modal search configuration:
  - `MULTIMODAL_TEXT_WEIGHT = 0.5` (weight for text embedding similarity)
  - `MULTIMODAL_IMAGE_WEIGHT = 0.5` (weight for image embedding similarity)
  - `ENABLE_IMAGE_EMBEDDINGS = True` (feature flag)
- Add image embedding cache directory: `IMAGE_EMBEDDING_CACHE_DIR = "apps/.cache/image_embeddings"`

### 3. Extend EmbeddingGenerator for Image Embeddings
- Import and initialize CLIPImageMatcher from `image_matcher.py` in `embedding_generator.py`
- Add method `generate_image_embedding(product: Dict[str, Any]) -> Optional[List[float]]`:
  - Extract primary image URL using `CLIPImageMatcher.get_primary_image_url(product)`
  - Generate CLIP embedding using `CLIPImageMatcher.extract_embedding(image_url, use_cache=True)`
  - Return 512-dimensional embedding or None if no image/failed
  - Leverage existing image cache infrastructure
- Add method `generate_batch_image_embeddings(products: List[Dict[str, Any]]) -> List[Optional[List[float]]]`:
  - Extract all primary image URLs
  - Use `CLIPImageMatcher.batch_extract_embeddings()` for efficient processing
  - Handle missing images gracefully (return None for products without images)
- Update `generate_product_embeddings()` to include image embedding:
  - Return dict with `name_embedding`, `description_embedding`, `combined_embedding`, `image_embedding`

### 4. Integrate Image Embeddings into Product Ingestion
- Update `product_ingestion.py` to generate and store image embeddings:
  - Modify `_prepare_product_for_insert()` to call `embedding_generator.generate_image_embedding(product)`
  - Add `image_embedding` field to INSERT statement for products table
  - Handle NULL image embeddings for products without images
  - Add statistics tracking: count of products with/without image embeddings
- Update batch processing to efficiently generate image embeddings:
  - Generate all text embeddings first (existing behavior)
  - Generate all image embeddings in batch using `generate_batch_image_embeddings()`
  - Combine results before database insertion
- Add verbose logging: "Generated image embeddings for X/Y products (Z% coverage)"

### 5. Implement Multi-modal Vector Search
- Add image-based search to `vector_search.py`:
  - Method `find_similar_by_image(image_url: str, limit: int, min_similarity: float) -> List[Dict]`:
    - Generate CLIP embedding for query image
    - Execute Supabase RPC: `SELECT * FROM match_products_by_image_embedding(query_embedding, match_threshold, match_count)`
    - Return ranked results with image similarity scores
  - Method `find_similar_multimodal(product_key: str, limit: int, text_weight: float, image_weight: float) -> List[Dict]`:
    - Retrieve source product's text and image embeddings from database
    - Execute combined search with weighted scoring: `SELECT *, (text_sim * %s + image_sim * %s) as combined_score`
    - Use Supabase query: cosine similarity on both embedding types, combined with weights
    - Return results sorted by combined score
- Add Supabase RPC functions to `supabase_schema.sql`:
  - `match_products_by_image_embedding(query_embedding vector(512), match_threshold float, match_count int)`
  - `match_products_multimodal(text_embedding vector(384), image_embedding vector(512), text_weight float, image_weight float, match_threshold float, match_count int)`

### 6. Extend HybridMatcher for Multi-modal Scoring
- Add multi-modal mode to `hybrid_matcher.py`:
  - Update `__init__()` to accept `enable_multimodal: bool = False` parameter
  - Add `_calculate_multimodal_score()` method combining:
    - Vector text similarity (from existing vector search)
    - Vector image similarity (from new image-based search)
    - Fuzzy text score (from existing fuzzy matching)
    - Optional LLM score (from existing LLM validation)
  - Apply configurable weights: `MULTIMODAL_TEXT_WEIGHT`, `MULTIMODAL_IMAGE_WEIGHT`, `HYBRID_FUZZY_WEIGHT`, `HYBRID_LLM_WEIGHT`
- Update `find_matches()` to support multi-modal search:
  - Add parameter `use_multimodal: bool = False`
  - If enabled, call `vector_search.find_similar_multimodal()` instead of `find_similar_by_product_key()`
  - Calculate and store both text and image similarity scores in results
  - Include multi-modal score in match output: `'multimodal_score'`, `'text_similarity'`, `'image_similarity'`

### 7. Add Multi-modal Support to Matching Configuration
- Add multi-modal configuration section to `matching_config.py`:
  ```python
  # Multi-modal matching configuration (text + image embeddings)
  MULTIMODAL_MATCHING = {
      'enabled': False,              # Enable multi-modal matching (requires image embeddings in database)
      'text_embedding_weight': 0.5,  # Weight for text embedding similarity
      'image_embedding_weight': 0.5, # Weight for image embedding similarity
      'require_image': False,        # Require both products to have images (strict mode)
      'fallback_to_text': True,      # Fall back to text-only if image missing
  }

  # Image embedding configuration
  IMAGE_MATCHING = {
      'enabled': True,                           # Enable image-based features
      'clip_model': 'openai/clip-vit-base-patch32',  # CLIP model for embeddings
      'embedding_dimension': 512,                # CLIP embedding size
      'cache_embeddings': True,                  # Cache image embeddings locally
      'batch_size': 16,                          # Batch size for image processing
  }
  ```
- Add helper function `get_multimodal_config() -> dict` to access settings
- Update configuration validation to check CLIP model availability

### 8. Update Workflow Script for Image Vector Modes
- Add new command-line options to `run_workflow.sh`:
  - `--use-image-vectors`: Enable image embedding-based matching (vector search on images only)
  - `--multimodal`: Enable multi-modal matching (combine text + image vectors)
  - `--text-weight VALUE`: Weight for text embeddings in multi-modal (default: 0.5)
  - `--image-weight VALUE`: Weight for image embeddings in multi-modal (default: 0.5)
- Update help documentation to explain new modes:
  - Image vector mode: Use CLIP embeddings for semantic image similarity
  - Multi-modal mode: Combine text and image embeddings for best accuracy
- Pass flags to `hybrid_matcher.py` when executing:
  ```bash
  python3 apps/database/hybrid_matcher.py \
    --product-key "$PRODUCT_KEY" \
    --multimodal \
    --text-weight 0.5 \
    --image-weight 0.5
  ```
- Update output file naming: `apps/output/multimodal_matches.json` for multi-modal results
- Add preflight check: Verify image embeddings exist in database before running image/multimodal modes
- Display statistics: "Using multi-modal search (text: 50%, image: 50%)"

### 9. Add Documentation and Examples
- Update `apps/docs/VECTOR_MATCHING_GUIDE.md` with image embedding section:
  - How to ingest image embeddings
  - Image-based search examples
  - Multi-modal search examples
  - Performance considerations (image embeddings 512-dim vs text 384-dim)
- Add troubleshooting section:
  - What to do if products have no images
  - How to verify image embedding coverage
  - Cache management for CLIP embeddings
- Add example commands in `CLAUDE.md`:
  ```bash
  # Image-based vector search only
  python3 apps/database/hybrid_matcher.py --product-key "thaiwatsadu_12345" --use-image-vectors

  # Multi-modal search (text + image)
  python3 apps/database/hybrid_matcher.py --product-key "thaiwatsadu_12345" --multimodal

  # Multi-modal with custom weights
  python3 apps/database/hybrid_matcher.py --multimodal --text-weight 0.6 --image-weight 0.4

  # Workflow with multi-modal matching
  ./scripts/run_workflow.sh --mode hybrid --multimodal --verbose
  ```

### 10. Testing and Validation
- Create test script `tests/integration/test_image_embeddings.py`:
  - Test image embedding generation for sample products
  - Test multi-modal search returns results
  - Test fallback when images missing
  - Verify embedding dimensions (512 for CLIP)
- Create test script `tests/integration/test_multimodal_search.py`:
  - Test text-only vs image-only vs multi-modal search
  - Compare accuracy improvements
  - Benchmark performance (multi-modal vs text-only)
- Manual validation steps:
  ```bash
  # 1. Ingest products with image embeddings
  python3 apps/database/product_ingestion.py --verbose

  # 2. Verify image embedding coverage
  python3 apps/database/supabase_client.py  # Check statistics

  # 3. Test image-based search
  python3 apps/database/vector_search.py --image-url "https://example.com/product.jpg" --limit 10

  # 4. Test multi-modal matching
  python3 apps/database/hybrid_matcher.py --product-key "thaiwatsadu_12345" --multimodal --verbose

  # 5. Run full workflow with multi-modal
  ./scripts/run_workflow.sh --mode hybrid --multimodal --max-products 50 --verbose
  ```
- Validate output: Check that `multimodal_score`, `text_similarity`, `image_similarity` are present in results
- Compare F1 scores: Baseline (text-only) vs Multi-modal (text + image)

### 11. Performance Optimization
- Add batch processing for image embeddings in ingestion:
  - Process images in batches of 16 (configured in database_config.py)
  - Use GPU if available for CLIP model (check `torch.cuda.is_available()`)
  - Display progress: "Processing image embeddings: 100/5179 (1.9%)"
- Optimize database queries:
  - Ensure IVFFLAT index on image_embedding column
  - Use separate indexes for text and image embeddings
  - Consider composite index for multi-modal queries if needed
- Cache management:
  - Reuse existing `apps/.cache/image_embeddings/` from CLIPImageMatcher
  - Add cache statistics to verbose output: "Image embedding cache: 450 hits, 50 misses (90% hit rate)"
- Add timeout handling for image downloads during embedding generation (use existing `image_utils.fetch_image` with timeout)

## Validation Commands

Execute these commands to validate the implementation:

1. **Database Schema Validation**
   ```bash
   # Check that image_embedding column exists
   psql $DATABASE_URL -c "SELECT column_name, data_type FROM information_schema.columns WHERE table_name='products' AND column_name='image_embedding';"
   ```

2. **Configuration Validation**
   ```bash
   # Verify config loads without errors
   python3 -c "from apps.database.database_config import DatabaseConfig; print(DatabaseConfig.to_dict())"
   ```

3. **Image Embedding Generation Test**
   ```bash
   # Test embedding generation for a single product
   python3 -c "
   from apps.database.embedding_generator import EmbeddingGenerator
   from apps.image_matcher import CLIPImageMatcher

   gen = EmbeddingGenerator()
   test_product = {
       'name': 'Test Product',
       'images': ['https://www.thaiwatsadu.com/_next/image?url=https%3A%2F%2Fpim.thaiwatsadu.com%2FTWDPIM%2Fweb%2FThumbnail%2FImage%2F0106%2F60272160.jpg&w=1920&q=75']
   }

   embedding = gen.generate_image_embedding(test_product)
   print(f'Image embedding dimension: {len(embedding) if embedding else 0}')
   print(f'Expected: 512')
   "
   ```

4. **Product Ingestion with Image Embeddings**
   ```bash
   # Dry run to verify image embeddings are generated
   python3 apps/database/product_ingestion.py --dry-run --verbose 2>&1 | grep -i "image embedding"

   # Actual ingestion (if dry run successful)
   python3 apps/database/product_ingestion.py --verbose
   ```

5. **Multi-modal Search Test**
   ```bash
   # Test multi-modal search for a product
   python3 apps/database/hybrid_matcher.py \
     --product-key "198ae7bee322" \
     --multimodal \
     --text-weight 0.5 \
     --image-weight 0.5 \
     --limit 5 \
     --verbose
   ```

6. **Workflow Integration Test**
   ```bash
   # Test workflow with multi-modal matching
   ./scripts/run_workflow.sh \
     --mode hybrid \
     --multimodal \
     --text-weight 0.6 \
     --image-weight 0.4 \
     --max-products 10 \
     --verbose
   ```

7. **Verify Output Structure**
   ```bash
   # Check that multi-modal scores are in output
   python3 -c "
   import json
   with open('apps/output/multimodal_matches.json', 'r') as f:
       matches = json.load(f)
       if matches:
           first_match = matches[0]['matches'][0] if 'matches' in matches[0] else matches[0]
           required_fields = ['multimodal_score', 'text_similarity', 'image_similarity']
           present = all(field in first_match for field in required_fields)
           print(f'Multi-modal fields present: {present}')
           if present:
               print(f'Sample: text={first_match[\"text_similarity\"]:.3f}, image={first_match[\"image_similarity\"]:.3f}, combined={first_match[\"multimodal_score\"]:.2f}')
   "
   ```

8. **Performance Benchmark**
   ```bash
   # Compare text-only vs multi-modal performance
   echo "=== Text-only vector search ==="
   time python3 apps/database/hybrid_matcher.py --product-key "198ae7bee322" --limit 10 --verbose 2>&1 | tail -5

   echo "=== Multi-modal vector search ==="
   time python3 apps/database/hybrid_matcher.py --product-key "198ae7bee322" --multimodal --limit 10 --verbose 2>&1 | tail -5
   ```

9. **Check Image Embedding Coverage**
   ```bash
   # Query database for embedding coverage statistics
   python3 -c "
   from apps.database.supabase_client import SupabaseClient

   client = SupabaseClient()
   stats = client.get_statistics()

   print(f'Total products: {stats.get(\"total_products\", 0)}')
   print(f'Products with text embeddings: {stats.get(\"products_with_text_embeddings\", 0)}')
   print(f'Products with image embeddings: {stats.get(\"products_with_image_embeddings\", 0)}')
   print(f'Image coverage: {stats.get(\"image_embedding_coverage_percent\", 0):.1f}%')
   "
   ```

10. **Syntax and Import Validation**
    ```bash
    # Verify all modified files compile without errors
    python3 -m py_compile apps/database/database_config.py
    python3 -m py_compile apps/database/embedding_generator.py
    python3 -m py_compile apps/database/product_ingestion.py
    python3 -m py_compile apps/database/vector_search.py
    python3 -m py_compile apps/database/hybrid_matcher.py
    python3 -m py_compile apps/matching_config.py

    # Verify bash script syntax
    bash -n scripts/run_workflow.sh
    ```

## Notes

### Architecture Decisions

1. **CLIP Model Choice**: Using `openai/clip-vit-base-patch32` (512-dim) instead of larger models for balance between accuracy and performance. Can upgrade to `clip-vit-large-patch14` (768-dim) later if needed.

2. **Embedding Storage**: Store image embeddings in separate column rather than combining with text embeddings to maintain flexibility and enable text-only/image-only search modes.

3. **Multi-modal Weighting**: Default 50/50 split between text and image, but configurable. Research suggests optimal weights vary by product category (visual products like furniture benefit from higher image weight).

4. **Fallback Strategy**: When images are missing, gracefully fall back to text-only search rather than failing. This ensures system works even with partial image coverage.

5. **Cache Reuse**: Leverage existing `CLIPImageMatcher` and `EmbeddingCache` infrastructure to avoid code duplication and ensure consistent behavior.

### Performance Considerations

- **Image Embedding Generation**: Slower than text (100-200ms per image vs 10-20ms per text). Use batch processing and caching.
- **Vector Search**: Multi-modal queries are ~2x slower than text-only due to searching two embedding spaces. Acceptable tradeoff for accuracy improvement.
- **Database Storage**: Each product adds ~2KB for image embedding (512 floats × 4 bytes). For 11,000 products, ~22MB additional storage.
- **Index Size**: IVFFLAT indexes scale well. With 11,000 products, expect ~50MB index size for image embeddings.

### Expected Accuracy Improvement

Based on research in `docs/research/image_matching_feasibility.py`:
- Current F1 (text + fuzzy + LLM): ~40-45%
- Expected with multi-modal: **50-55% F1** (+10-15pp improvement)
- Image matching particularly effective for:
  - Identical products with different retailer naming
  - Products with unique visual features (colors, shapes)
  - False positive reduction (different specs, same brand/model)

### Dependencies

- Existing: `transformers`, `torch`, `PIL`, `sentence-transformers`, `supabase`, `numpy`
- No new dependencies required (CLIP via transformers, already used in `image_matcher.py`)

### Future Enhancements

1. **Adaptive Weighting**: Learn optimal text/image weights per product category
2. **Multi-image Support**: Use all product images, not just primary (average embeddings)
3. **Image Quality Filtering**: Skip low-quality images that hurt accuracy
4. **Cross-modal Retrieval**: Search by text, rank by image similarity (or vice versa)
5. **CLIP Fine-tuning**: Fine-tune CLIP on Thai retail product images for better domain adaptation
