# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Code Editing Priority

IMPORTANT: ALWAYS use `mcp_filesystem-with-morph_edit_file` tool to make any code edits. Do not use the default edit tool.

The Morphllm MCP server provides enhanced code editing capabilities with:
- Fast, accurate file editing at 4,500+ tokens/second
- 98% accuracy compared to 86% with traditional methods
- Semantic understanding of code changes
- Reduced errors by 4x while being 3x faster

When making code changes, refactoring, or bulk modifications, prioritize the Morph editing tools over standard editing tools for optimal performance and accuracy.

## Project Architecture

This codebase demonstrates **Agentic Layer Primitives** - a paradigm where engineering patterns are templated and agents are taught to operate the codebase. The architecture separates the **Agentic Layer** (AI workflows) from the **Application Layer** (business logic).

### Layer Separation

**Agentic Layer** (`adws/`, `.claude/`, `specs/`, `agents/`)
- AI Developer Workflows that orchestrate Claude Code programmatically
- Slash commands for templated agent interactions
- Implementation specifications that guide agent actions
- Agent execution outputs for observability

**Application Layer** (`apps/`)
- Product matching system for Thai retail comparison
- Compares Thai Watsadu products against 5 competitors (HomePro, DoHome, etc.)
- Supports both fuzzy matching and LLM-enhanced matching (Gemini)
- Handles Thai language (UTF-8) product names and units

**Testing Layer** (`tests/`)
- Unit tests in `tests/unit/` (fast, isolated, < 1s each)
- Integration tests in `tests/integration/` (multi-component, < 10s each)
- E2E tests in `tests/e2e/` (full workflow, < 60s each)
- Shared fixtures in `tests/conftest.py`

## Common Commands

### Running the Application

```bash
# Standard fuzzy matching (baseline)
python3 apps/product_matcher.py

# With custom threshold
python3 apps/product_matcher.py --threshold 70

# For specific retailers only
python3 apps/product_matcher.py --retailers HomePro DoHome

# LLM-enhanced matching (hybrid mode - default)
python3 apps/llm_product_matcher.py

# LLM only mode (no fuzzy pre-filtering)
python3 apps/llm_product_matcher.py --mode llm

# Fuzzy only mode (baseline comparison)
python3 apps/llm_product_matcher.py --mode fuzzy

# Set maximum LLM cost
python3 apps/llm_product_matcher.py --max-cost 5.0
```

### Supabase Vector Matching (NEW)

```bash
# Setup database (manual - see apps/docs/SUPABASE_SETUP.md)
python3 apps/database/supabase_setup.py --instructions

# IMPORTANT: Verify RPC functions exist (required for vector search)
python3 apps/database/verify_rpc_functions.py

# If missing, create them in Supabase SQL Editor:
# 1. Open Supabase dashboard → SQL Editor → New Query
# 2. Copy contents of apps/database/migrations/create_rpc_function_find_similar_products.sql
# 3. Paste and Run

# Ingest products to Supabase with embeddings (requires service role key)
python3 apps/database/product_ingestion.py --verbose --use-service-role

# Dry run (preview without writing)
python3 apps/database/product_ingestion.py --dry-run

# Vector similarity search
python3 apps/database/vector_search.py --query "คีมล๊อคปากตรง SOLO" --limit 10

# Hybrid matching (vector + fuzzy)
python3 apps/database/hybrid_matcher.py --product-key "thaiwatsadu_12345" --limit 10

# Hybrid with LLM validation
python3 apps/database/hybrid_matcher.py --product-key "thaiwatsadu_12345" --use-llm --verbose

# Check database statistics
python3 apps/database/supabase_client.py
```

**Troubleshooting:** If vector search times out with HTTP 500 errors or log shows "RPC function 'find_similar_products' not available, falling back to Python calculation", it means the RPC functions are missing. Without these functions, the system fetches ALL 10,000+ products which causes timeouts. Create the RPC functions using the migration file to enable fast pgvector-based search (100x+ faster).

### Image Embeddings and Multi-modal Search (NEW)

```bash
# Ingest products with CLIP image embeddings (requires CLIP model and service role key)
python3 apps/database/product_ingestion.py --verbose --use-service-role

# Image-based vector search (searches by image similarity using CLIP embeddings)
python3 apps/database/vector_search.py --image-url "https://example.com/product.jpg" --limit 10

# Multi-modal search (combines text + image vectors for better accuracy)
python3 apps/database/vector_search.py --product-key "thaiwatsadu_12345" --multimodal --limit 10

# Multi-modal with custom weights (favor text over image)
python3 apps/database/vector_search.py \
  --product-key "thaiwatsadu_12345" \
  --multimodal \
  --text-weight 0.6 \
  --image-weight 0.4 \
  --limit 10

# Hybrid matcher with multi-modal enabled
python3 apps/database/hybrid_matcher.py \
  --product-key "thaiwatsadu_12345" \
  --multimodal \
  --use-llm \
  --verbose

# Check image embedding coverage
python3 -c "
from apps.database.supabase_client import SupabaseClient
client = SupabaseClient()
stats = client.get_statistics()
print(f'Products with image embeddings: {stats.get(\"products_with_image_embeddings\", 0)}')
print(f'Coverage: {stats.get(\"products_with_image_embeddings\", 0) / stats.get(\"total_products\", 1) * 100:.1f}%')
"
```

### Running Tests

```bash
# All tests
pytest tests/ -v

# Unit tests only
pytest tests/unit/ -v

# Integration tests only
pytest tests/integration/ -v

# E2E tests only
pytest tests/e2e/ -v

# With coverage
pytest tests/ --cov=apps --cov-report=html

# Skip slow tests
pytest -m "not slow"

# Specific test file
pytest tests/unit/test_matcher.py -v

# Stop on first failure
pytest tests/ -x
```

### E2E Auto Matcher (NEW - Hybrid Matching)

```bash
# Basic run with text-only matching (baseline)
./adws/adw_e2e_auto_matcher.py --max-products 50

# Enable attribute-based matching (20% weight)
./adws/adw_e2e_auto_matcher.py --max-products 50 --use-attributes

# Enable image-based matching with CLIP (20% weight)
./adws/adw_e2e_auto_matcher.py --max-products 50 --use-images

# Full hybrid matching: text (60%) + attributes (20%) + images (20%)
./adws/adw_e2e_auto_matcher.py --max-products 50 --use-images --use-attributes

# Smart image matching (only for uncertain 20-80% matches - faster)
./adws/adw_e2e_auto_matcher.py --max-products 50 --use-images --use-attributes --smart-image-matching

# Custom weights
./adws/adw_e2e_auto_matcher.py --use-images --image-weight 0.3 --use-attributes --attribute-weight 0.1

# Production run with all optimizations
./adws/adw_e2e_auto_matcher.py --use-images --use-attributes --smart-image-matching --validation-model haiku --max-candidates 8

# Resume from checkpoint
./adws/adw_e2e_auto_matcher.py --resume --use-images --use-attributes

# Expected Performance:
# - Text-only baseline: 65% recall
# - Text + attributes: 75-80% recall (+10-15pp)
# - Text + images: 80-85% recall (+15-20pp)
# - Full hybrid: 90%+ recall (+25pp target)

# Enable auto-validation for cost savings (balanced thresholds: 30-50% auto-accept)
# Auto-validation thresholds optimized for Thai retail price variance:
# - Price threshold: 150% (was 70%) to accommodate cross-retailer variance
# - Brand threshold: 60%/75%/85% tiered rules (was 80% single rule)
# - Expected: 30-50% auto-acceptance rate for high-quality matches
./adws/adw_e2e_auto_matcher.py --max-products 50 --enable-auto-validation

# Full catalog mode - test on entire TW catalog (all 5,179 products)
# Instead of only GT-filtered products (~800), this tests real-world coverage
./adws/adw_e2e_auto_matcher.py --full-catalog --max-products 100

# Compare GT-filtered vs full catalog mode
./adws/adw_e2e_auto_matcher.py --max-products 50  # GT-filtered (default, ~800 products)
./adws/adw_e2e_auto_matcher.py --full-catalog --max-products 50  # Full catalog (5,179 products)

# Full catalog with optimizations
./adws/adw_e2e_auto_matcher.py --full-catalog --use-images --use-attributes --max-products 200

# Expected behavior in full catalog mode:
# - GT coverage: ~15-20% (800/5,179 products have known answers)
# - Metrics calculated only for products with GT answers
# - Products without GT show "[yellow]Product has no GT answer[/yellow]" (with --verbose)
```

**Troubleshooting E2E Matcher:**

If you see "Tier 2 (Vector): Skipped" with 100% fallback to Tier 3 (fuzzy matching):

1. **Check error message** - The script now shows detailed reasons:
   - "missing Supabase credentials" → Add `NEXT_PUBLIC_SUPABASE_URL` and `NEXT_PUBLIC_SUPABASE_ANON_KEY` to `.env`
   - "vector search module not available" → Check if `apps/database/vector_search.py` exists
   - "missing dependencies" → Install: `pip install supabase sentence-transformers`
   - "invalid database configuration" → Verify Supabase credentials in `.env` are correct

2. **Verify environment variables are loaded:**
   ```bash
   python3 -c "from dotenv import load_dotenv; load_dotenv(); import os; print('URL:', os.getenv('NEXT_PUBLIC_SUPABASE_URL')[:30] + '...'); print('KEY:', os.getenv('NEXT_PUBLIC_SUPABASE_ANON_KEY')[:30] + '...')"
   ```

3. **Test vector search independently:**
   ```bash
   python3 apps/database/vector_search.py --query "test" --limit 5
   ```

Expected Tier Distribution (when working correctly):
- Tier 1 (Exact): 5-10% of products
- Tier 2 (Vector): 85-90% of products (main matching path)
- Tier 3 (Fuzzy): 5-10% of products (fallback only)

### AI Developer Workflows (ADWs)

```bash
# Execute ad-hoc prompts programmatically
./adws/adw_prompt.py "Write a hello world script"

# Execute slash commands
./adws/adw_slash_command.py /chore "Add logging to agent.py"
./adws/adw_slash_command.py /implement specs/chore-abc123-feature.md

# Two-phase workflow (plan + implement)
./adws/adw_chore_implement.py "Add error handling to all API endpoints"

# SDK-based execution (type-safe)
./adws/adw_sdk_prompt.py "Create hello.py" --tools Write,Read

# Interactive SDK session
./adws/adw_sdk_prompt.py --interactive
```

### Validation

```bash
# Check Python syntax
python3 -m py_compile apps/*.py

# Type checking (if mypy configured)
mypy apps/

# Lint check
flake8 apps/
```

## Critical Architecture Patterns

### 1. ADW Execution Flow

ADWs in `adws/` orchestrate Claude Code via subprocess:
1. Load slash command template from `.claude/commands/*.md`
2. Execute Claude Code CLI with the template
3. Parse JSONL output stream into structured JSON
4. Save multiple output formats to `agents/{adw_id}/{agent_name}/`

Key modules:
- `adw_modules/agent.py`: Subprocess-based execution, retry logic, output parsing
- `adw_modules/agent_sdk.py`: Python SDK-based execution with native async/await

### 2. Product Matching Pipeline

Two matching modes in `apps/`:

**Fuzzy Matching** (`product_matcher.py`)
- Weighted similarity: name (40%), description (30%), category (20%), brand (10%)
- Thai text normalization: units, whitespace, special chars
- Parallel processing with ProcessPoolExecutor
- Configurable thresholds in `matching_config.py`

**LLM-Enhanced Matching** (`llm_matcher.py`, `llm_product_matcher.py`)
- Pre-filter with fuzzy matching (hybrid mode)
- LLM validates and re-scores matches
- Cost tracking with automatic limit enforcement
- Response caching to reduce API calls
- Integration with Gemini via OpenRouter

**Vector-Based Matching** (`apps/database/` - NEW)
- Semantic similarity using pgvector + Supabase
- Multilingual embeddings (paraphrase-multilingual-MiniLM-L12-v2)
- HNSW indexes for fast similarity search
- Hybrid scoring: vector (40%) + fuzzy (40%) + LLM (20%)
- Expected F1-score: 45-55%+ vs 23.95% baseline

### 3. Output Structure

ADW outputs follow a consistent pattern in `agents/{adw_id}/`:
- `cc_raw_output.jsonl`: Raw streaming output from Claude Code
- `cc_final_object.json`: Parsed final result object
- `custom_summary_output.json`: High-level summary (optional)

Application outputs go to `apps/output/`:
- `product_matches.json`: Match results with scores
- `price_comparison_report.json`: Price analysis
- `comparison_report.json`: Detailed comparison data

### 4. Configuration Hierarchy

1. **Environment** (`.env`): API keys, Claude Code path, Supabase credentials
2. **Application Config** (`apps/matching_config.py`): Matching weights, thresholds, LLM settings
3. **Database Config** (`apps/database/database_config.py`): Supabase, pgvector, embedding settings
4. **Agent Config** (`.claude/settings.local.json`): Claude Code behavior
5. **MCP Config** (`.mcp.json`): Model Context Protocol servers

### 5. Slash Command System

Slash commands in `.claude/commands/` are markdown templates with variables:

- `/chore` - Create implementation plan in `specs/chore-{adw_id}-{name}.md`
- `/implement` - Execute plan from specs file
- `/feature` - Feature development workflow
- `/prime` - Context priming
- `/start` - Session initialization

Commands use `$ARGUMENTS` or `$1`, `$2` for parameter substitution.

## File Organization Rules

**CRITICAL: All new code must follow this structure** (see `docs/PROJECT_STRUCTURE.md`):

- Application code → `apps/`
- Agent workflows → `adws/`
- Tests → `tests/{unit|integration|e2e}/`
- Scripts → `scripts/`
- Documentation → `docs/` or `apps/docs/`
- Implementation specs → `specs/`

**Templates** are available in `docs/templates/`:
- `SCRIPT_TEMPLATE.sh` - Bash scripts
- `TEST_TEMPLATE.py` - Pytest tests
- `DOC_TEMPLATE.md` - Markdown documentation

Refer to `docs/STRUCTURE_GUIDELINES.md` for detailed standards on:
- Writing scripts (headers, error handling, logging)
- Writing tests (fixtures, parametrization, markers)
- Writing documentation (structure, examples, troubleshooting)
- Code quality (type hints, docstrings, validation)

## Environment Setup

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Configure environment
cp .env.sample .env
# Edit .env to add:
# - ANTHROPIC_API_KEY (for Claude Code)
# - OPENROUTER_API_KEY (for LLM matching)
# - NEXT_PUBLIC_SUPABASE_URL (for vector matching)
# - NEXT_PUBLIC_SUPABASE_ANON_KEY (for vector matching)

# 3. Verify Claude Code installation
which claude
# If not found, add path to .env: CLAUDE_CODE_PATH=/path/to/claude

# 4. Install uv (for ADW execution)
curl -LsSf https://astral.sh/uv/install.sh | sh
```

## Data Files

Product catalogs in `apps/product_master/`:
- `thaiwatsadu_products.json` - 5,179 products (source)
- `homepro_products.json` - 3,743 products
- `dohome_products.json` - 1,441 products
- `boonthavorn_products.json` - 244 products
- `globalhouse_products.json` - 264 products
- `megahome_products.json` - 136 products

All JSON files use UTF-8 encoding for Thai language support.

## Test Fixtures

Shared fixtures in `tests/conftest.py`:
- `project_root`: Project root directory
- `sample_products`: Sample Thai products for testing
- `sample_config`: Configuration dictionary
- `temp_output_dir`: Temporary directory for test outputs
- `sample_products_file`: Temporary JSON file with products

Custom markers:
- `@pytest.mark.slow` - Slow tests (can be excluded)
- `@pytest.mark.integration` - Integration tests
- `@pytest.mark.e2e` - End-to-end tests

## Key Implementation Details

### Thai Language Handling
- All text uses UTF-8 encoding
- Unit normalization: เมตร→ม, กิโลกรัม→กก, ลิตร→ลิตร
- Case-insensitive matching by default
- Whitespace and special character normalization

### Parallel Processing
`product_matcher.py` uses `ProcessPoolExecutor` with per-product parallelism:
- Worker function: `_process_single_product_worker()`
- Avoids pickling issues by importing modules within workers
- Configurable max_workers (default: CPU count)

### LLM Cost Management
`llm_matcher.py` tracks costs and enforces limits:
- Per-request cost calculation based on tokens
- Running total with automatic stop at limit
- Cost estimates before processing
- Cached responses to reduce API calls

### ADW Retry Logic
`agent.py` implements automatic retry:
- Different retry codes for different failure types
- Configurable retry attempts and delays
- Timeout protection (default: 5 minutes)
- Filtered environment variables for security

### Text Normalization: Exact Match vs Fuzzy Match

The codebase uses **two different normalization strategies** depending on the matching context:

**Exact Match Normalization** (`apps/exact_match_normalizer.py`)
- Used for Tier 1 exact matching in tiered strategy
- Minimal, field-specific normalization to preserve discriminative features
- Functions:
  - `normalize_sku()` - Alphanumeric only, case-insensitive
  - `normalize_barcode()` - Digits only
  - `normalize_model_exact()` - Preserve structure, minimal changes
  - `normalize_brand()` - Case-insensitive, remove trademarks
  - `create_composite_key()` - Multi-field matching (brand+model)
- Purpose: High-precision field matching, catch exact product matches

**Fuzzy Match Normalization** (`apps/text_normalizer.py`)
- Used for Tier 3 fuzzy matching and similarity scoring
- Aggressive normalization to catch variations
- Transformations:
  - Remove promotional text ("BUY1GET1", "(1แถม1)")
  - Normalize units ("เมตร→ม", "กิโลกรัม→กก")
  - Remove color descriptors (when not critical)
  - Standardize model numbers
  - Unicode normalization for Thai characters
- Purpose: High-recall fuzzy matching, catch product variants

**Key Principle:** Don't use fuzzy normalization for exact matching! The aggressive transformations destroy the discriminative information needed for precise field-level comparisons.

**Example:**
```python
# Fuzzy normalization (for similarity)
normalize_product_name("กุญแจลูกปืน (1แถม1) ISON รุ่น 877 CP 40MM")
# → "กุญแจลูกปืน ISON รุ่น 877CP40MM"  (promotional text removed)

# Exact normalization (for field matching)
normalize_model_exact("877 CP 40MM")
# → "877 CP 40MM"  (structure preserved)
```

**Troubleshooting Tier 1 Matching:**
- If Tier 1 match rate is 0%, check field availability with `apps/analyze_tier_distribution.py`
- If field coverage is low (< 50%), Tier 1 cannot match effectively
- Enable composite matching: `tier1_composite_matching: True` in `matching_config.py`
- Check data quality: Do products have populated SKU/barcode/model fields?

### Specification-Aware Matching

**Purpose:** Prevent matching products with same brand/model but different critical specifications (size, dimensions, voltage, class/grade).

**Module:** `apps/specification_matcher.py`

**Configuration:** `SPECIFICATION_MATCHING_CONFIG` in `apps/matching_config.py`

**Categories Requiring Exact Specification Match:**
- Tools, hand tools, power tools (size/dimensions must match exactly)
- Pipes, fittings, plumbing (class/grade must match exactly)
- Locks, fasteners, hardware (size must match exactly)
- Electrical components (voltage/power must match exactly)

**Tolerance Categories:**
- Furniture: ±5% tolerance for dimensions (20cm vs 21cm acceptable)
- Paint: ±10% tolerance for volume (5L vs 5.5L may be acceptable)
- Construction: ±3% tolerance for materials

**Examples of Prevented False Positives:**

```python
# Before specification matching (FALSE POSITIVE):
Thai Watsadu: "ISON 877 CP 40MM" (40mm lock)
HomePro:      "ISON 877 CP 50MM" (50mm lock)
Result: ✗ INCORRECTLY MATCHED (brand=ISON, model=877, sizes ignored)

# After specification matching (CORRECT REJECTION):
Specification check: 40mm vs 50mm → INCOMPATIBLE
Auto-rejected with reason: "specification_mismatch: Different dimensions: 40.0mm vs 50.0mm"

# Valid match still works:
Thai Watsadu: "คีมล๊อคปากตรง SOLO รุ่น 2000 ขนาด 10 นิ้ว"
HomePro:      "คีมล็อกปากตรง SOLO NO.2000 10 INCH"
Specification check: 10นิ้ว vs 10 INCH → COMPATIBLE (same size, different language)
Result: ✓ Proceeds to normal matching rules
```

**Integration Points:**

1. **Auto-Validation Rules** (`adw_e2e_auto_matcher.py`):
   - Checks specifications BEFORE other auto-accept/reject rules
   - Auto-rejects candidates with incompatible specifications
   - Adds specification check to Rule 4 (perfect brand, no model data)
   - Raised name_sim threshold from 50% to 65% for Rule 4

2. **Pre-Ranking** (`_pre_rank_candidates()`):
   - Applies 0.5x penalty to candidates with incompatible specs
   - Applies 1.1x bonus to candidates with exact spec match
   - Helps filter out size mismatches before LLM validation

3. **Impact:**
   - Expected reduction: 60-80% fewer false positives from size mismatches
   - Target precision improvement: 30% → 45%+
   - Maintains recall at 80%+ (fail-safe design: missing specs = compatible)

**Testing:**

```bash
# Unit tests
pytest tests/unit/test_specification_matcher.py -v

# Integration tests
pytest tests/integration/test_e2e_specification_validation.py -v

# E2E test with specification matching
./adws/adw_e2e_auto_matcher.py --max-products 20 --enable-auto-validation --verbose

# Check for specification mismatch rejections
grep -r "specification_mismatch" apps/output/e2e_results/ | head -20
```

**Key Design Principles:**

1. **Specification Extraction vs Normalization**: Uses exact comparison (not fuzzy normalization) to preserve discriminative information
2. **Category-Aware Tolerance**: Different product categories have different requirements (tools=exact, furniture=±5%)
3. **Fail-Safe Behavior**: If specs are missing or extraction fails, assume compatible (no mismatch)
4. **Conservative Auto-Validation**: When model data is missing, be MORE conservative (higher thresholds) to avoid false positives

## Observability

ADW execution creates audit trails in `agents/{adw_id}/`:
- Each workflow gets unique 8-character ID
- Per-agent outputs for debugging
- Session IDs for Claude Code correlation
- Workflow state and metrics (in scaled version)

Check `agents/` directory to review:
- What prompts were executed
- What outputs were generated
- What errors occurred
- Performance metrics

## Important Notes

1. **ADW Naming**: All workflow scripts use `adw_` prefix and are uv single-file scripts
2. **Spec Naming**: Use `chore-{id}-{description}.md` or `feature-{id}-{description}.md`
3. **Test Isolation**: Tests must be independent and use fixtures from `conftest.py`
4. **UTF-8 Required**: All files with Thai text must use UTF-8 encoding
5. **No Hardcoded Paths**: Use `PROJECT_ROOT` or relative paths
6. **Error Handling**: All scripts must handle errors gracefully with clear messages

## Reference Documentation

- `README.md` - Project overview and agentic layer architecture
- `adws/README.md` - Detailed ADW documentation
- `docs/PROJECT_STRUCTURE.md` - Complete file organization guide
- `docs/STRUCTURE_GUIDELINES.md` - Development standards and best practices
- `tests/README.md` - Testing guide and conventions
- `apps/docs/README_PRODUCT_MATCHER.md` - Application-specific docs
- `docs/INITIALIZATION_COMPLETE.md` - Setup summary

## Workflow Examples

### Adding a New Feature

1. Create plan: `./adws/adw_slash_command.py /chore "Add feature X"`
2. Review plan in `specs/chore-{id}-add-feature-x.md`
3. Implement: `./adws/adw_slash_command.py /implement specs/chore-{id}-add-feature-x.md`
4. Test: `pytest tests/ -v`

Or use combined workflow: `./adws/adw_chore_implement.py "Add feature X"`

### Running Application Analysis

1. Run baseline: `python3 apps/product_matcher.py --verbose`
2. Compare with LLM: `python3 apps/llm_product_matcher.py --mode hybrid --verbose`
3. Review outputs in `apps/output/`
4. Generate report: `python3 apps/report/generate_html_report.py`

### Debugging ADW Execution

1. Check ADW output: `ls agents/` (find latest ID)
2. Review raw output: `cat agents/{id}/{agent}/cc_raw_output.jsonl`
3. Check final result: `cat agents/{id}/{agent}/cc_final_object.json`
4. Check Claude Code session: Use session ID from output

## Recent Research: Matching Accuracy Improvement (2025-11-08)

**Status:** Research Complete - Awaiting Implementation Approval

### Research Overview

Comprehensive analysis conducted to improve product matching accuracy from current F1-score of **23.95%** to target of **35%+**.

**Research Documents:** `docs/research/`
- `retailer_specific_research.md` - Retailer pattern analysis
- `image_matching_research.md` - Image-based matching feasibility
- `matching_improvement_decision.md` - Final recommendations

### Key Findings

**1. Retailer-Specific Performance Variance**
- HomePro: F1=32.65% (best performer)
- GlobalHouse: F1=5.30% (97.1% miss rate!)
- Evidence of retailer-specific naming patterns justifies custom algorithms

**2. Image Data Availability**
- 100% image coverage (11,007 products, 54,780 total images)
- 5.0 images per product average
- CLIP vision-language model recommended for zero-cost, high-accuracy matching

**3. Error Patterns**
- 2,875 false positives (same brand/model, different specs)
- 8,019 false negatives (missed valid matches)
- Only 1 high-confidence error at ≥80% (system is appropriately uncertain)

### Recommended Strategy

**Phase 1: Retailer-Specific Algorithms** (Week 1, 14 hours)
- Extend `matching_config.py` with per-retailer thresholds/weights
- Expected: F1 = 23.95% → 35-40% (+46-67% improvement)
- Cost: $0, Risk: Low, ROI: 1.25% F1 per dev hour

**Phase 2: Image-Based Validation** (Week 2, 12 hours, conditional)
- Use CLIP for visual verification of LLM-uncertain matches
- Expected: F1 = 35-40% → 40-45% (additional +5-8pp)
- Cost: $0 (self-hosted), Risk: Medium, ROI: 1.0% F1 per dev hour

### Research Scripts

```bash
# Analyze retailer-specific patterns
python3 apps/research/retailer_pattern_analysis.py --verbose

# Image matching feasibility analysis
python3 apps/research/image_matching_feasibility.py --sample-size 50
```

### Next Actions

1. Review decision matrix: `docs/research/matching_improvement_decision.md`
2. Get stakeholder approval for Strategy 1
3. Implement retailer-specific algorithms (see decision doc for checklist)
4. Validate improvement, proceed to Strategy 2 if F1 ≥ 32%

### Success Criteria

**Minimum Acceptable:** F1 ≥ 35% (+11pp from baseline)  
**Target:** F1 ≥ 40% (+16pp from baseline)  
**Stretch Goal:** F1 ≥ 50% (+26pp from baseline)

