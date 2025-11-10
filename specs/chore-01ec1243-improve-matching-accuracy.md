# Chore: Improve Product Matching Accuracy with Image-Based and Retailer-Specific Strategies

## Metadata
adw_id: `01ec1243`
prompt: `base on the latest matching result, we need to carefully ultra think and comup with the solution to improve accuracy, user idea are use image to be key factor and think about matching algorithm require  seperate by retail website or not, those are just an idea you need to  verify and 100% sure before implement`

## Chore Description

Based on the latest matching results analysis (`apps/output/comparison_summary.txt`), the current system shows **POOR performance**:

**Current Metrics (URL-Verified, Full-SKU Coverage):**
- **Precision: 37.36%** - 2,875 incorrect matches out of 4,590 total
- **Recall: 17.62%** - Missing 8,019 valid matches out of 9,734 expected
- **F1-Score: 23.95%** - Overall balance between precision and recall
- **Accuracy: 13.60%** - Only 1,715 correct matches

**Critical Issues Identified:**
1. **High False Negative Rate (82.4%)** - Missing most valid matches
2. **High False Positive Rate (62.6% of matches found are wrong)**
3. **86 High-Confidence Errors (>80%)** - System confidently makes wrong matches
4. **Retailer-Specific Performance Variance:**
   - HomePro: F1=32.65% (best among active retailers)
   - DoHome: F1=28.98%
   - Boonthavorn: F1=32.98%
   - GlobalHouse: F1=5.30% (very poor)
   - Many retailers: 0% (no matches found)

This chore will **research, design, and validate** two potential improvement strategies:

### Strategy 1: Image-Based Visual Similarity Matching
**Hypothesis:** Product images can provide visual features (shape, color, packaging) that text alone cannot capture, especially for similar products with minor specification differences.

**Research Questions:**
1. Does the existing product data include image URLs? (✓ Confirmed: `images` field with multiple URLs)
2. What are the trade-offs between image similarity models (ResNet, CLIP, etc.)?
3. What is the expected cost and latency for image processing at scale (5,179 base products)?
4. Can image matching reduce high-confidence errors (e.g., same brand/model but different colors)?

### Strategy 2: Retailer-Specific Matching Algorithms
**Hypothesis:** Different retailers have different product naming conventions, data quality, and catalog structures. A one-size-fits-all algorithm may not work optimally.

**Research Questions:**
1. Is there evidence of retailer-specific patterns in false negatives/positives?
2. Should we use different matching weights per retailer?
3. Should we use different fuzzy thresholds per retailer?
4. What is the implementation complexity vs. performance gain trade-off?

**IMPORTANT:** This is a **RESEARCH AND VALIDATION** phase. We will **NOT implement** until we have:
- Data-driven evidence supporting the strategies
- Clear ROI analysis (cost, latency, complexity vs. accuracy improvement)
- Validated prototypes with measurable improvements
- Decision matrix for go/no-go on each strategy

## Relevant Files

### Current Matching System
- **`apps/product_matcher.py`** - Baseline fuzzy matching engine (weighted similarity)
- **`apps/llm_matcher.py`** - LLM-enhanced matcher using Gemini (hybrid mode)
- **`apps/llm_product_matcher.py`** - CLI wrapper for LLM matching
- **`apps/matching_config.py`** - Configuration: weights, thresholds, LLM settings
- **`apps/gemini_prompts.py`** - Prompt engineering for LLM matching

### Data Files
- **`apps/product_master/thaiwatsadu_products.json`** - 5,179 source products (with `images` field)
- **`apps/product_master/homepro_products.json`** - 3,743 competitor products
- **`apps/product_master/dohome_products.json`** - 1,441 competitor products
- **`apps/product_master/boonthavorn_products.json`** - 244 competitor products
- **`apps/product_master/globalhouse_products.json`** - 264 competitor products
- **`apps/product_master/megahome_products.json`** - 136 competitor products

### Validation and Testing
- **`apps/test_script/compare_matches.py`** - URL-verified validation (current metrics source)
- **`apps/test_awnser/test_awnser.json`** - 10,028 ground truth matches
- **`apps/output/comparison_report.json`** - Detailed validation report
- **`apps/output/comparison_summary.txt`** - Current performance analysis

### Configuration
- **`matching_config.py:9-20`** - Current matching weights (brand=20%, model=20%, name=25%)
- **`matching_config.py:32-39`** - Fuzzy matching thresholds (brand=85%, model=80%, name=60%)
- **`matching_config.py:119-157`** - LLM configuration (Gemini via OpenRouter)

### New Files

#### Strategy 1: Image-Based Matching
- **`apps/image_matcher.py`** - Image similarity matching module
- **`apps/research/image_matching_feasibility.py`** - Feasibility analysis script
- **`apps/research/image_matching_prototype.py`** - Prototype implementation
- **`docs/research/image_matching_research.md`** - Research findings and recommendations

#### Strategy 2: Retailer-Specific Algorithms
- **`apps/research/retailer_pattern_analysis.py`** - Analyze retailer-specific patterns
- **`apps/research/retailer_specific_weights.py`** - Test retailer-specific configurations
- **`apps/matching_config_per_retailer.py`** - Retailer-specific configuration (if validated)
- **`docs/research/retailer_specific_research.md`** - Research findings and recommendations

#### Decision Documents
- **`docs/research/matching_improvement_decision.md`** - Final decision matrix and recommendations

## Step by Step Tasks

IMPORTANT: Execute every step in order, top to bottom. This is a **RESEARCH-DRIVEN** approach - we validate before we build.

### 1. Analyze Current System Performance by Retailer
**Goal:** Understand retailer-specific failure patterns to validate Strategy 2 hypothesis

- Read `apps/output/comparison_report.json` and extract per-retailer metrics
- Analyze false negative patterns by retailer:
  - HomePro: 2,772 missed matches (71.7% of expected)
  - GlobalHouse: 1,750 missed matches (97.1% of expected)
  - DoHome: 1,286 missed matches (75.1% of expected)
- Analyze false positive patterns by retailer:
  - HomePro: 1,741 incorrect matches
  - DoHome: 807 incorrect matches
- Extract sample mismatches for pattern analysis (product name formats, brand representation, etc.)
- Document findings in `docs/research/retailer_specific_research.md`

### 2. Research Image-Based Matching Feasibility
**Goal:** Determine if image matching is technically and economically viable

- Verify image data availability:
  - Check image URL coverage in product data (% of products with images)
  - Test image URL accessibility (sample 50 URLs to check for broken links)
  - Analyze image quality/resolution (can we extract meaningful features?)
- Research image similarity approaches:
  - **Option A:** Traditional CV (ResNet features + cosine similarity) - Fast, free, moderate accuracy
  - **Option B:** Vision-Language Models (CLIP) - Slower, free (self-hosted), high accuracy
  - **Option C:** Cloud Vision APIs (Google Vision, AWS Rekognition) - Fast, paid, high accuracy
- Calculate cost and latency estimates:
  - Base products: 5,179
  - Total competitor products: 5,828
  - Potential comparisons: 5,179 × 5,828 = 30.2M (need pre-filtering!)
  - With fuzzy pre-filter (top 20): 5,179 × 20 = 103,580 image comparisons
- Create prototype script: `apps/research/image_matching_prototype.py`
  - Test on 50 sample product pairs (10 true matches, 40 false matches)
  - Measure accuracy improvement vs. text-only
  - Measure latency per comparison
  - Document trade-offs
- Document findings in `docs/research/image_matching_research.md`

### 3. Prototype Retailer-Specific Pattern Analysis
**Goal:** Identify concrete, data-driven patterns that justify retailer-specific algorithms

- Create analysis script: `apps/research/retailer_pattern_analysis.py`
- Analyze product naming conventions by retailer:
  - Brand name placement (prefix vs. suffix)
  - Model number formats (with/without prefix, spacing)
  - Unit representation (Thai units vs. numeric)
  - Special character usage (hyphens, spaces, slashes)
- Analyze text quality by retailer:
  - Average name length
  - Description completeness
  - Brand/model field population rate
  - Category standardization
- Analyze matching score distributions by retailer:
  - Mean fuzzy scores for true positives vs. false positives per retailer
  - Optimal threshold per retailer (precision-recall curve analysis)
- Test hypothesis: Run matching with retailer-specific weights
  - HomePro: Test higher brand weight (currently 20%)
  - GlobalHouse: Test lower name weight, higher model weight
  - Measure F1-score improvement vs. baseline
- Document findings in `docs/research/retailer_specific_research.md`

### 4. Evaluate High-Confidence Error Patterns
**Goal:** Understand why system makes confident wrong matches (86 cases >80%)

- Extract all 86 high-confidence errors from `comparison_report.json`
- Categorize error types:
  - Same brand/model but different specs (color, size, voltage)
  - Similar product names but different product types
  - Incomplete/inaccurate competitor data
  - Algorithmic bias (over-weighting certain fields)
- Determine if image matching would help:
  - For "different color" errors: YES (visual verification)
  - For "different size" errors: MAYBE (if visible in image)
  - For "different product type" errors: NO (need better text parsing)
- Determine if retailer-specific weights would help:
  - If errors concentrated in specific retailers: YES
  - If errors uniform across retailers: NO
- Document findings with examples in both research documents

### 5. Cost-Benefit Analysis
**Goal:** Quantify ROI for each strategy before implementation

Create `docs/research/matching_improvement_decision.md` with:

**Image-Based Matching:**
- **Pros:**
  - Expected accuracy improvement: TBD (from prototype)
  - Reduces "same product, different spec" errors
  - Complements text-based matching
- **Cons:**
  - Implementation complexity: Medium-High
  - Latency: +X seconds per product (from prototype)
  - Cost: $X if using cloud APIs (from research)
  - Maintenance: Image URL updates, broken links
- **Go/No-Go Decision Criteria:**
  - IF accuracy improvement >15% AND (latency <2s OR cost <$0.01 per match): **GO**
  - ELSE: **NO-GO**

**Retailer-Specific Algorithms:**
- **Pros:**
  - Expected accuracy improvement: TBD (from analysis)
  - Addresses root cause of retailer-specific failures
  - Low latency overhead
- **Cons:**
  - Implementation complexity: Medium
  - Maintenance: Need to tune per retailer, update when retailer changes data format
  - Configuration explosion: 5+ retailer configs vs. 1 global config
- **Go/No-Go Decision Criteria:**
  - IF F1-score improvement >10% for at least 2 major retailers: **GO**
  - ELSE: **NO-GO**

### 6. Create Implementation Plan (Conditional)
**Goal:** IF strategies are validated, create detailed implementation plan

- IF Image Matching = GO:
  - Design architecture: Pre-filter with fuzzy → Image similarity → LLM re-ranking
  - Define integration points with existing matcher
  - Estimate implementation timeline
  - Define success metrics
- IF Retailer-Specific = GO:
  - Design configuration structure (extend `matching_config.py`)
  - Define per-retailer weight overrides
  - Define per-retailer threshold overrides
  - Estimate implementation timeline
  - Define success metrics
- IF BOTH = NO-GO:
  - Document alternative improvement strategies (better text normalization, LLM prompt tuning, etc.)
  - Recommend next steps

### 7. Validate Findings with Stakeholder Review
**Goal:** Ensure research is thorough and recommendations are sound

- Review all research documents for completeness
- Ensure all hypotheses are tested with data
- Ensure all cost/latency estimates are realistic
- Ensure all trade-offs are clearly documented
- Prepare executive summary with clear recommendations
- Get approval before implementation phase

### 8. Update Project Documentation
**Goal:** Document research phase and preserve findings

- Update `README.md` with research findings summary
- Update `CLAUDE.md` with new decision-making process
- Archive research scripts in `apps/research/` with README
- Update `.gitignore` if needed for large image files or temporary data

## Validation Commands

Execute these commands to validate the research is complete:

**Check Research Documents Exist:**
```bash
ls -la docs/research/image_matching_research.md
ls -la docs/research/retailer_specific_research.md
ls -la docs/research/matching_improvement_decision.md
```

**Check Research Scripts Exist:**
```bash
ls -la apps/research/image_matching_feasibility.py
ls -la apps/research/image_matching_prototype.py
ls -la apps/research/retailer_pattern_analysis.py
```

**Validate Research Scripts Run Without Errors:**
```bash
python3 apps/research/retailer_pattern_analysis.py --verbose
python3 apps/research/image_matching_feasibility.py --sample-size 50
```

**Verify Data Accessibility:**
```bash
# Check image URLs are accessible (sample test)
python3 -c "
import json
import requests
from pathlib import Path

with open('apps/product_master/thaiwatsadu_products.json', 'r') as f:
    products = json.load(f)

# Test first 10 products with images
tested = 0
accessible = 0
for p in products[:10]:
    if 'images' in p and p['images']:
        tested += 1
        try:
            r = requests.head(p['images'][0], timeout=5)
            if r.status_code == 200:
                accessible += 1
        except:
            pass

print(f'Image URL Test: {accessible}/{tested} accessible')
"
```

**Check Analysis Results:**
```bash
# Verify retailer analysis produced concrete findings
grep -i "recommendation" docs/research/retailer_specific_research.md
grep -i "decision" docs/research/matching_improvement_decision.md
```

**Validate Decision Matrix:**
```bash
# Ensure decision document has clear GO/NO-GO for each strategy
grep -E "(GO|NO-GO)" docs/research/matching_improvement_decision.md
```

## Notes

### Critical Success Factors

1. **Data-Driven Decision Making:**
   - Every recommendation MUST be backed by quantitative analysis
   - Use comparison_report.json as ground truth
   - Measure improvements against current baseline (F1=23.95%)

2. **Cost Awareness:**
   - Image matching at scale can be expensive (cloud APIs) or slow (self-hosted)
   - LLM costs are already tracked - don't add unbounded costs
   - Latency matters for user experience

3. **Retailer-Specific Considerations:**
   - HomePro has most test data (3,866 expected matches) - validate improvements here first
   - GlobalHouse has worst performance (F1=5.30%) - understand why before fixing
   - Some retailers have 0% matches - may need different approach (not just weight tuning)

4. **Image Matching Gotchas:**
   - Product images may show packaging vs. actual product
   - Angle/lighting variations may confuse similarity models
   - Some products inherently look similar (e.g., white paint cans)
   - Images may be watermarked, logo-heavy, or low-quality

5. **Avoid Over-Engineering:**
   - If simple fixes (adjust thresholds, improve normalization) can get 10% improvement, do that first
   - Complex solutions increase maintenance burden
   - Start with highest-ROI, lowest-complexity improvements

### Current System Context

**Matching Pipeline:**
1. **Stage 1 (Fuzzy):** Text-based pre-filtering using weighted similarity
   - Weights: name=25%, brand=20%, model=20%, dimensions=12%, category=8%, description=5%, material=5%, color=5%
   - Thresholds: brand≥85%, model≥80%, name≥60%
2. **Stage 2 (LLM):** Gemini re-scoring for uncertain matches (40%-80% confidence range)
   - Model: google/gemini-2.5-flash-lite via OpenRouter
   - Cost tracking: ~$0.01 per product with caching
3. **Stage 3 (Validation):** URL-verified exact matching against test answers

**Known Limitations:**
- Text normalization may miss Thai language nuances
- Fuzzy matching struggles with similar product families (e.g., "COOL DIAMONDSHIELD 15" vs. "COOL DIAMONDSHIELD 10")
- LLM helps but doesn't solve fundamental data quality issues
- No visual verification currently

### Success Metrics

**Minimum Acceptable Improvement:**
- F1-Score: 23.95% → **35%+** (46% improvement)
- Precision: 37.36% → **50%+**
- Recall: 17.62% → **30%+**
- High-Confidence Errors: 86 → **<50**

**Target Improvement (Stretch Goal):**
- F1-Score: 23.95% → **50%+** (>100% improvement)
- Precision: 37.36% → **70%+**
- Recall: 17.62% → **50%+**
- High-Confidence Errors: 86 → **<20**

**Per-Retailer Minimum:**
- HomePro: F1=32.65% → **45%+**
- DoHome: F1=28.98% → **40%+**
- GlobalHouse: F1=5.30% → **20%+** (major improvement needed)

### Research Timeline Estimate

- **Step 1-2 (Analysis & Image Research):** 4-6 hours
- **Step 3-4 (Retailer Analysis & Error Review):** 4-6 hours
- **Step 5-6 (Cost-Benefit & Planning):** 2-4 hours
- **Step 7-8 (Review & Documentation):** 2-3 hours
- **Total:** 12-19 hours (1.5-2.5 days)

**IMPORTANT:** Do NOT proceed to implementation until:
1. All research documents are complete
2. Decision matrix shows clear GO for at least one strategy
3. Stakeholder approval is received
4. Success metrics and rollback plan are defined
