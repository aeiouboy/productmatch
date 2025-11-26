# Ground Truth Data Structure for E2E Matching

## Overview

The E2E auto matcher uses **cross-referenced ground truth files** to ensure accurate testing. These files guarantee that both the source (Thai Watsadu) and target (retailer) URLs exist in their respective catalogs.

## File Naming Convention

```
ground_truth_{source}_x_{target}.json
```

- `_x_` = cross-referenced (bidirectional validation)
- Both sides have verified URLs that exist in current catalogs

## Cross-Referenced Files

### Available Files

| File | Description | Count |
|------|-------------|-------|
| `ground_truth_thaiwatsadu_x_boonthavorn.json` | TW products with valid Boonthavorn matches | 195 pairs |
| `ground_truth_boonthavorn_x_thaiwatsadu.json` | Boonthavorn URLs for validation | 195 entries |
| `ground_truth_thaiwatsadu_x_homepro.json` | TW products with valid HomePro matches | 2532 pairs |
| `ground_truth_homepro_x_thaiwatsadu.json` | HomePro URLs for validation | 2532 entries |

### Location

```
apps/test_awnser/ground_truth_by_retailer/cleaned/
```

## Data Structure

### File 1: Source Products (INPUT)

`ground_truth_thaiwatsadu_x_{retailer}.json`

```json
{
  "url": "https://www.thaiwatsadu.com/th/sku/60249251",
  "product_key": "ท่อประปา 3/4 x4 m.แบบธรรมดา THAIPPR SDR11 2.5*2.5*400 cm เขียว",
  "retailer": "ThaiWatsadu",
  "category": "plumbing_agriculture",
  "current_price": 138.0,
  "original_price": 138.0,
  "promotion_price": null,
  "availability": "in_stock",
  "product_name": "ท่อประปา 3/4 x4 m.แบบธรรมดา THAIPPR SDR11 2.5*2.5*400 cm เขียว",
  "brand": "THAI PP-R",
  "sku": "60249251"
}
```

### File 2: Expected Matches (VALIDATION)

`ground_truth_{retailer}_x_thaiwatsadu.json`

```json
{
  "url": "https://www.boonthavorn.com/thai-pp-r-1069582?page=1",
  "product_key": "ท่อประปา 3/4 x4 m.แบบธรรมดา THAIPPR SDR11 2.5*2.5*400 cm เขียว",
  "retailer": "Boonthavorn",
  "category": "plumbing_agriculture",
  "current_price": 138.0,
  "original_price": 138.0,
  "product_name": "ท่อประปา 3/4 x4 m.แบบธรรมดา THAIPPR SDR11 2.5*2.5*400 cm เขียว",
  "brand": "THAI PP-R"
}
```

## Key Concept: `product_key` as JOIN Key

The `product_key` field is **identical** in both files for matching pairs. This is how the system knows which retailer URL is the correct match for each Thai Watsadu product.

```
TW File:    product_key = "ท่อประปา 3/4 x4 m..."  →  TW URL
                    ↓
              (SAME KEY)
                    ↓
Boon File:  product_key = "ท่อประปา 3/4 x4 m..."  →  Expected Boonthavorn URL
```

## Matching Flow

```
┌─────────────────────────────────────────────────────────────┐
│  INPUT: TW Product from ground_truth_thaiwatsadu_x_*.json  │
│  - product_name: "ท่อประปา 3/4 x4m THAIPPR SDR11..."       │
│  - brand: "THAI PP-R"                                       │
│  - sku: "60249251"                                          │
└───────────────────────────┬─────────────────────────────────┘
                            │
                            ▼
┌─────────────────────────────────────────────────────────────┐
│  SEARCH: In retailer catalog (e.g., 244 Boonthavorn)       │
│  - Tier 1: Exact match (brand + model + SKU)               │
│  - Tier 2: Vector search (semantic similarity)             │
│  - Tier 3: Fuzzy text matching                             │
└───────────────────────────┬─────────────────────────────────┘
                            │
                            ▼
┌─────────────────────────────────────────────────────────────┐
│  LLM VALIDATION: Compare top candidates                    │
│  - Are they the same product? Yes/No                       │
│  - Confidence score                                         │
└───────────────────────────┬─────────────────────────────────┘
                            │
                            ▼
┌─────────────────────────────────────────────────────────────┐
│  OUTPUT: Best matched retailer URL                         │
│  "https://www.boonthavorn.com/thai-pp-r-1069582"          │
└───────────────────────────┬─────────────────────────────────┘
                            │
                            ▼
┌─────────────────────────────────────────────────────────────┐
│  EVALUATION: Compare vs Expected URL from GT               │
│  - Lookup by product_key in ground_truth_*_x_thaiwatsadu   │
│  - ✓ Match = Correct (recall +1)                           │
│  - ✗ No match = Missed                                     │
└─────────────────────────────────────────────────────────────┘
```

## Why Cross-Referenced Files?

### Problem with Separate Files

Previously, separate files were used:
- `ground_truth_thaiwatsadu_cleaned.json` (2138 products)
- `ground_truth_boonthavorn_cleaned.json` (244 products)

**Issue:** Only ~116 products overlap (5.4%). Random sampling would select many TW products that have NO valid Boonthavorn match, causing false negatives.

### Solution: Cross-Referenced Files

Cross-referenced files guarantee:
1. Every TW product has a verified Boonthavorn URL that exists
2. Every Boonthavorn entry has a corresponding TW product
3. 100% of test cases are valid (no false negatives from stale data)

## Testing Modes

The E2E auto matcher supports two testing modes that separate **INPUT** (what products to match) from **VALIDATION** (what answers we know).

### Mode 1: GT-Filtered Testing (Default)

Use products from Ground Truth as INPUT. 100% of test cases have known correct answers.

```bash
# Default: Only tests products that have GT answers
uv run adws/adw_e2e_auto_matcher.py \
  --retailers Boonthavorn \
  --use-cleaned-gt \
  --max-products 50
```

**Characteristics:**
- INPUT: Products from cross-referenced GT files (195 for Boonthavorn, 2532 for HomePro)
- VALIDATION: 100% coverage (all products have known answers)
- Precision/Recall: Accurately measurable
- Use case: Algorithm benchmarking, regression testing

### Mode 2: Full Catalog Testing (--full-catalog)

Use real TW catalog as INPUT. Only ~15% have GT answers for validation.

```bash
# Full catalog: Tests all TW products, GT used only for validation
uv run adws/adw_e2e_auto_matcher.py \
  --full-catalog \
  --retailers Boonthavorn \
  --max-products 50
```

**Characteristics:**
- INPUT: Full Thai Watsadu catalog (5,179 products)
- VALIDATION: ~15% coverage (only products with GT can be validated)
- Precision/Recall: Only calculated for products with GT answers
- Use case: Real-world testing, coverage analysis

### Comparison

| Aspect | GT-Filtered (Default) | Full Catalog (--full-catalog) |
|--------|----------------------|-------------------------------|
| Input Source | GT files | Real TW catalog |
| Total Products | ~200-2500 (per retailer) | 5,179 |
| GT Coverage | 100% | ~15% |
| Measurable Accuracy | All products | Only GT-matched products |
| Use Case | Benchmarking | Real-world testing |

### Example Output (Full Catalog Mode)

```
╭──────────────────── GT Coverage Analysis ────────────────────╮
│ Total Products:    50                                        │
│ With GT Answer:    8 (16.0%)                                 │
│ Without GT:        42 (84.0%)                                │
│                                                               │
│ Metrics (GT-matched only):                                   │
│   Precision: 87.5%                                           │
│   Recall:    70.0%                                           │
│   F1:        77.8%                                           │
│                                                               │
│ Unknown Products:                                            │
│   Matches Found:   35                                        │
│   Avg Confidence:  65.2%                                     │
╰──────────────────────────────────────────────────────────────╯
```

## Usage

```bash
# GT-filtered testing (default) - for accuracy benchmarking
uv run adws/adw_e2e_auto_matcher.py \
  --retailers Boonthavorn \
  --use-cleaned-gt \
  --max-products 50

# Full catalog testing - for real-world simulation
uv run adws/adw_e2e_auto_matcher.py \
  --full-catalog \
  --retailers Boonthavorn \
  --max-products 50

# For HomePro
uv run adws/adw_e2e_auto_matcher.py \
  --retailers HomePro \
  --use-cleaned-gt \
  --max-products 100
```

## Results Comparison

| Scenario | Recall |
|----------|--------|
| Old GT (random products, stale URLs) | 0% |
| Cross-referenced GT | **80%** |

## File Field Reference

| Field | Description | Used For |
|-------|-------------|----------|
| `url` | Product URL on the retailer's website | Matching validation |
| `product_key` | Unique identifier (TW product name) | JOIN key between files |
| `retailer` | Retailer name (ThaiWatsadu, Boonthavorn, etc.) | Filtering |
| `product_name` | Display name of the product | Fuzzy/Vector matching |
| `brand` | Product brand | Tier 1 exact matching |
| `sku` | Stock keeping unit | Tier 1 exact matching |
| `category` | Product category | Attribute matching |
| `current_price` | Current selling price | Price comparison |

## Creating New Cross-Referenced Files

To create cross-referenced files for a new retailer:

1. Generate per-retailer GT files from master GT
2. Filter to only entries where URL exists in catalog
3. Find product_keys that exist in BOTH TW and retailer cleaned files
4. Create two output files with matching product_keys

See `apps/test_awnser/ground_truth_by_retailer/` for examples.
