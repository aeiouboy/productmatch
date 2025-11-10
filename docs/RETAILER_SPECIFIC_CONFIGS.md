# Retailer-Specific Matching Configuration

**Status:** ✅ Implemented (Phase 1 - Complete)
**Date:** 2025-11-08
**Author:** Claude Code
**ADW ID:** c2c21103

## Overview

This document describes the retailer-specific configuration system implemented to improve product matching accuracy. The system enables per-retailer customization of fuzzy matching thresholds and field weights based on empirical research findings.

## Problem Statement

**Baseline Performance:** F1-Score = 23.95% (POOR)

Research analysis revealed significant performance variance across retailers:
- **HomePro:** F1 = 32.65%, 1,741 false positives (same brand/model, different specs)
- **GlobalHouse:** F1 = 5.30%, 97.1% false negative rate (1,750 missed matches!)
- **DoHome:** F1 = 28.98%, 807 false positives (similar to HomePro)
- **Boonthavorn:** F1 = 32.98% (reasonable performance)
- **MegaHome:** F1 = 31.34% (reasonable performance)

**Key Findings:**
- Retailer-specific naming conventions differ significantly
- Name lengths vary from 35.6 chars (Boonthavorn) to 57.8 chars (GlobalHouse)
- Brand prefix usage varies from 0% (MegaHome) to 81.4% (DoHome)
- False positive patterns: Same brand/model with different specs (Base A vs B, 15-year vs 10-year grade)
- False negative patterns: Missing valid matches due to naming structure differences

## Solution: Retailer-Specific Configuration Overrides

### Architecture

The configuration system provides three levels of customization:

1. **Global Configuration** (`MATCHING_WEIGHTS`, `FUZZY_MATCHING`)
   - Default weights and thresholds used when no retailer-specific config exists
   - Applies to Boonthavorn and MegaHome (already performing well)

2. **Retailer-Specific Overrides** (`RETAILER_SPECIFIC_CONFIG`)
   - Per-retailer customized weights and thresholds
   - Currently defined for: HomePro, GlobalHouse, DoHome
   - Includes rationale and expected improvement documentation

3. **Helper Functions**
   - `get_retailer_config(retailer_name, config_type)` - Retrieve retailer config
   - `get_weight_for_retailer(field_name, retailer_name)` - Get field weight
   - `get_fuzzy_threshold(field_name, retailer_name)` - Get fuzzy threshold

## Retailer-Specific Configurations

### HomePro Configuration

**Rationale:** Reduce false positives from same brand/model but different specs

**Evidence:**
- 1,741 false positives (highest among all retailers)
- Example errors: BEGER DIAMONDSHIELD Base A vs Base B, 15-year vs 10-year grade
- 32.65% F1-score baseline

**Strategy:** STRICTER thresholds + HIGHER model weight

**Fuzzy Matching Thresholds:**
```python
'min_brand_similarity': 90,      # INCREASED from 85
'min_model_similarity': 85,      # INCREASED from 80
'min_name_similarity': 65,       # INCREASED from 60
```

**Field Weights:**
```python
'model': 30,                     # INCREASED from 20 (critical for variant distinction)
'description': 10,               # INCREASED from 5 (detailed descriptions available)
'product_name': 20,              # DECREASED from 25
'dimensions': 10,                # DECREASED from 12
```

**Expected Improvement:** F1: 32.65% → 42-45% (+30-38%)

### GlobalHouse Configuration

**Rationale:** Increase recall to fix catastrophic false negative rate

**Evidence:**
- 97.1% false negative rate (1,750 missed matches!)
- Longest average product name (57.8 chars)
- Different naming structure with prefixes (e.g., "04-TP HITACHI...")
- Only 5.30% F1-score baseline

**Strategy:** LOOSER thresholds + HIGHER name weight

**Fuzzy Matching Thresholds:**
```python
'min_brand_similarity': 80,      # DECREASED from 85
'min_model_similarity': 75,      # DECREASED from 80
'min_name_similarity': 55,       # DECREASED from 60
'min_category_similarity': 45,   # DECREASED from 50
'min_description_similarity': 35,# DECREASED from 40
```

**Field Weights:**
```python
'product_name': 35,              # INCREASED from 25 (most reliable field)
'model': 25,                     # INCREASED from 20
'brand': 15,                     # DECREASED from 20 (less reliable)
'category': 10,                  # INCREASED from 8
'description': 8,                # INCREASED from 5
'dimensions': 7,                 # DECREASED from 12 (less standardized)
'material': 0,                   # DECREASED from 5 (not reliable)
'color': 0,                      # DECREASED from 5 (not reliable)
```

**Expected Improvement:** F1: 5.30% → 20%+ (+277%!)

### DoHome Configuration

**Rationale:** Reduce false positives (similar to HomePro pattern)

**Evidence:**
- 807 false positives (same brand/model, different sizes)
- 81.4% of products have brand prefix in name
- Example errors: WINDOORS CE-04 100x200 vs 80x180
- 28.98% F1-score baseline

**Strategy:** STRICTER model threshold + HIGHER model weight

**Fuzzy Matching Thresholds:**
```python
'min_brand_similarity': 85,      # Keep same as global
'min_model_similarity': 85,      # INCREASED from 80
'min_name_similarity': 65,       # INCREASED from 60
```

**Field Weights:**
```python
'model': 30,                     # INCREASED from 20 (critical for size variants)
'description': 10,               # INCREASED from 5
'product_name': 20,              # DECREASED from 25 (brand already in name)
'dimensions': 10,                # DECREASED from 12
```

**Expected Improvement:** F1: 28.98% → 38-40% (+31-38%)

## Usage

### Automatic Application

The retailer-specific configuration is automatically applied during matching when the retailer name is known:

```python
# In product_matcher.py MinimalMatcher
for retailer, competitor_prods in competitor_products.items():
    # Create retailer-specific matcher
    matcher = MinimalMatcher(threshold, retailer_name=retailer)

    for comp_product in competitor_prods:
        overall_score, field_scores = matcher.calculate_match_score(tw_product, comp_product)
```

```python
# In ProductMatcher.calculate_match_score
def calculate_match_score(self, product1: Dict, product2: Dict, retailer_name: Optional[str] = None):
    # Use retailer-specific weights
    for field, score in field_scores.items():
        weight = config.get_weight_for_retailer(field, retailer_name)
        overall_score += (score * weight / 100.0)

    # Use retailer-specific thresholds for penalties
    brand_threshold = config.get_fuzzy_threshold('brand', retailer_name)
    if brand1 and brand2 and brand_score < brand_threshold:
        overall_score *= 0.80
```

```python
# In llm_matcher.py
for retailer, products in competitor_products.items():
    for product in products:
        # Calculate fuzzy score with retailer-specific config
        fuzzy_score, field_scores = self.fuzzy_matcher.calculate_match_score(
            source_product,
            product,
            retailer_name=retailer
        )
```

### Manual Configuration Retrieval

You can retrieve retailer-specific configurations programmatically:

```python
import matching_config as config

# Get complete configuration
homepro_config = config.get_retailer_config('HomePro', 'all')

# Get only fuzzy thresholds
fuzzy = config.get_retailer_config('HomePro', 'fuzzy_matching')

# Get only weights
weights = config.get_retailer_config('HomePro', 'weights')

# Get rationale
rationale = config.get_retailer_config('HomePro', 'rationale')

# Get specific weight
model_weight = config.get_weight_for_retailer('model', 'HomePro')
# Returns: 30

# Get specific threshold
brand_threshold = config.get_fuzzy_threshold('brand', 'HomePro')
# Returns: 90
```

### Fallback Behavior

If a retailer doesn't have specific configuration:

```python
# Unknown retailers use global configuration
unknown_config = config.get_retailer_config('UnknownRetailer', 'all')
# Returns: { 'fuzzy_matching': FUZZY_MATCHING, 'weights': MATCHING_WEIGHTS, ... }

# None retailer uses global configuration
weight = config.get_weight_for_retailer('model', None)
# Returns: MATCHING_WEIGHTS['model'] = 20
```

## Validation and Testing

### Configuration Validation

All configurations are validated at import time:

```bash
python3 apps/matching_config.py
```

Output:
```
Configuration validation passed ✓
Retailer-specific configs validated for: HomePro, GlobalHouse, DoHome
```

Validation checks:
- ✅ All weights sum to exactly 100%
- ✅ All thresholds are 0-100
- ✅ Dimension tolerance is 0-50%
- ✅ Retailer-specific weights sum to 100%
- ✅ Retailer-specific thresholds are 0-100

### Unit Tests

```bash
python3 tests/unit/test_retailer_config_simple.py
```

Tests:
- ✅ Retailer config retrieval (all, fuzzy_matching, weights, rationale)
- ✅ Stricter thresholds for HomePro
- ✅ Looser thresholds for GlobalHouse
- ✅ All weights sum to 100%
- ✅ Helper function behavior
- ✅ Backward compatibility
- ✅ Configuration validation

### Integration Tests

```bash
python3 tests/integration/test_retailer_matching_integration.py
```

Tests:
- ✅ calculate_match_score uses retailer config
- ✅ HomePro stricter matching behavior
- ✅ GlobalHouse looser matching behavior
- ✅ DoHome model weight emphasis
- ✅ All retailers produce valid scores

## Expected Impact

### Conservative Estimates

| Retailer | Baseline F1 | Target F1 | Improvement |
|----------|-------------|-----------|-------------|
| HomePro | 32.65% | 40-42% | +30-38% |
| GlobalHouse | 5.30% | 15-18% | +183-240% |
| DoHome | 28.98% | 36-38% | +24-31% |
| **Overall** | **23.95%** | **32-35%** | **+34-46%** |

### Optimistic Estimates

| Retailer | Baseline F1 | Target F1 | Improvement |
|----------|-------------|-----------|-------------|
| HomePro | 32.65% | 45%+ | +38%+ |
| GlobalHouse | 5.30% | 22-25% | +315-372% |
| DoHome | 28.98% | 40%+ | +38%+ |
| **Overall** | **23.95%** | **37-40%** | **+54-67%** |

### Success Criteria

**Minimum Acceptable:** Overall F1 ≥ 32% (+8pp from baseline)
**Target:** Overall F1 ≥ 35% (+11pp from baseline)
**Stretch Goal:** Overall F1 ≥ 40% (+16pp from baseline)

## Tuning Guidelines

### When to Adjust Thresholds

**If seeing too many FALSE POSITIVES (wrong matches):**
- ✅ INCREASE fuzzy thresholds (make stricter)
- ✅ INCREASE model weight
- ✅ INCREASE dimensions weight
- ✅ DECREASE description weight

**If seeing too many FALSE NEGATIVES (missed matches):**
- ✅ DECREASE fuzzy thresholds (make looser)
- ✅ INCREASE product_name weight
- ✅ INCREASE description weight
- ✅ DECREASE model weight (if models differ in naming)

### Configuration Template

```python
'RetailerName': {
    'rationale': (
        'Brief description of the problem. '
        'Evidence from research. '
        'Strategy to address the issue.'
    ),
    'fuzzy_matching': {
        'min_brand_similarity': 85,      # Adjust based on brand matching quality
        'min_model_similarity': 80,      # Adjust for model/variant distinction
        'min_name_similarity': 60,       # Adjust for name matching quality
        'min_category_similarity': 50,   # Optional
        'min_description_similarity': 40,# Optional
    },
    'weights': {
        'product_name': 25,              # Total must = 100
        'brand': 20,
        'model': 20,
        'category': 8,
        'description': 5,
        'dimensions': 12,
        'material': 5,
        'color': 5,
    },
    'expected_improvement': 'F1: X% → Y% (+Z%)',
}
```

### Measurement and Iteration

After implementing configuration changes:

1. Run full matching:
   ```bash
   python3 apps/llm_product_matcher.py --mode hybrid --verbose
   ```

2. Measure per-retailer F1:
   ```bash
   python3 apps/research/retailer_pattern_analysis.py --verbose
   ```

3. Compare results against baseline:
   - Check `apps/output/comparison_report.json`
   - Verify no retailer regression > 2%
   - Confirm target improvements achieved

4. Iterate if needed:
   - Analyze false positives/negatives
   - Adjust thresholds and weights
   - Re-run validation

## Rollback Plan

If retailer-specific configurations cause issues:

### Option 1: Disable for Specific Retailer

```python
# In matching_config.py, comment out problematic retailer
RETAILER_SPECIFIC_CONFIG = {
    # 'HomePro': { ... },  # Disabled temporarily
    'GlobalHouse': { ... },
    'DoHome': { ... },
}
```

### Option 2: Add Global Disable Flag

```python
# Add to matching_config.py
USE_RETAILER_SPECIFIC_CONFIG = False  # Set to False to disable

# In helper functions
def get_weight_for_retailer(field_name, retailer_name=None):
    if not USE_RETAILER_SPECIFIC_CONFIG or retailer_name is None:
        return MATCHING_WEIGHTS.get(field_name, 0)
    # ... rest of logic
```

### Option 3: Full Revert

```bash
git revert <commit-hash>
```

## Files Modified

- `apps/matching_config.py` - Added RETAILER_SPECIFIC_CONFIG, helper functions
- `apps/product_matcher.py` - Updated MinimalMatcher and ProductMatcher to use retailer configs
- `apps/llm_matcher.py` - Updated to pass retailer_name to fuzzy matcher
- `tests/unit/test_retailer_config_simple.py` - Unit tests for config
- `tests/integration/test_retailer_matching_integration.py` - Integration tests

## References

- **Research Decision Matrix:** `docs/research/matching_improvement_decision.md`
- **Retailer Analysis:** `docs/research/retailer_specific_research.md`
- **Performance Data:** `docs/research/retailer_pattern_analysis.json`
- **High-Confidence Errors:** `docs/research/high_confidence_errors.json`
- **Implementation Spec:** `specs/chore-c2c21103-implement-matching-accuracy-improvements.md`

## Next Steps

1. ✅ **Phase 1 Complete:** Retailer-specific algorithms implemented
2. ⏳ **Validation Pending:** Run full matching and measure actual F1 improvement
3. ⏳ **Decision Gate:** If F1 ≥ 32%, proceed to Phase 2 (Image-Based Validation)
4. ⏳ **Phase 2 (Conditional):** Implement image-based matching if Phase 1 succeeds

## Changelog

| Date | Author | Change |
|------|--------|--------|
| 2025-11-08 | Claude Code | Initial implementation of retailer-specific configurations |
