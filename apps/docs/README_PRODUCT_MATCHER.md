# Product Matching & Price Comparison System

A sophisticated product matching system that compares Thai Watsadu products against competitor retailers (HomePro, DoHome, Boonthavorn, GlobalHouse, MegaHome) using weighted fuzzy matching algorithms to identify similar products and analyze price differences.

## Overview

This system uses multiple product attributes with configurable weights to match products across different retailers:
- Product Name (30%)
- Brand (15%)
- Model (15%)
- Category (10%)
- Description (10%)
- Dimensions (10%)
- Material (5%)
- Color (5%)

## Features

- **Weighted Fuzzy Matching**: Sophisticated algorithm using rapidfuzz library with configurable weights
- **Multi-Retailer Comparison**: Compare against 5 major competitors simultaneously
- **Price Analysis**: Comprehensive price comparison with statistics and insights
- **Configurable Thresholds**: Adjust confidence thresholds to control match quality
- **Progress Tracking**: Real-time progress reporting during matching
- **Detailed Reporting**: Multiple output formats (JSON, human-readable text)
- **UTF-8 Thai Language Support**: Full support for Thai language text matching

## Files

### Core Scripts
- `product_matcher.py` - Main matching engine and CLI
- `matching_config.py` - Configuration for weights, thresholds, and settings

### Input Data
- `product_master/thaiwatsadu_products.json` - Thai Watsadu catalog (5,179 products)
- `product_master/homepro_products.json` - HomePro catalog (3,743 products)
- `product_master/dohome_products.json` - DoHome catalog (1,441 products)
- `product_master/boonthavorn_products.json` - Boonthavorn catalog (244 products)
- `product_master/globalhouse_products.json` - GlobalHouse catalog (264 products)
- `product_master/megahome_products.json` - MegaHome catalog (136 products)

### Output Files
- `output/product_matches.json` - Detailed match results with scores
- `output/price_comparison_report.json` - Structured price analysis
- `output/price_comparison_summary.txt` - Human-readable summary report

## Installation

### Requirements
- Python 3.8+
- rapidfuzz library

### Setup
```bash
# Install dependencies
pip install rapidfuzz

# Or using uv
uv pip install rapidfuzz
```

## Usage

### Basic Usage

Run with default settings (60% confidence threshold):
```bash
python3 apps/product_matcher.py
```

### Advanced Options

**Custom confidence threshold:**
```bash
python3 apps/product_matcher.py --threshold 70
```

**Compare against specific retailers only:**
```bash
python3 apps/product_matcher.py --retailers HomePro DoHome
```

**Enable verbose logging:**
```bash
python3 apps/product_matcher.py --verbose
```

**Custom output directory:**
```bash
python3 apps/product_matcher.py --output-dir ./my_results
```

**Combine options:**
```bash
python3 apps/product_matcher.py --threshold 75 --retailers HomePro --verbose
```

### Getting Help
```bash
python3 apps/product_matcher.py --help
```

## Configuration

### Matching Weights

Edit `matching_config.py` to adjust field weights:

```python
MATCHING_WEIGHTS = {
    'product_name': 30,      # Product name similarity
    'brand': 15,             # Brand matching
    'model': 15,             # Model number matching
    'category': 10,          # Category similarity
    'description': 10,       # Description text similarity
    'dimensions': 10,        # Physical dimensions
    'material': 5,           # Material composition
    'color': 5,              # Color matching
}
```

### Confidence Threshold

The minimum confidence threshold determines which matches are included in results:
- Default: 60%
- Recommended range: 60-80%
- Higher values = fewer, higher-quality matches
- Lower values = more matches, but may include false positives

### Fuzzy Matching Settings

Configure similarity algorithms and thresholds:

```python
FUZZY_MATCHING = {
    'algorithm': 'token_sort_ratio',  # Options: token_sort_ratio, ratio, partial_ratio
    'min_name_similarity': 70,        # Minimum similarity for product names
    'min_brand_similarity': 80,       # Minimum similarity for brand names
    'min_model_similarity': 85,       # Minimum similarity for model numbers
    'min_category_similarity': 60,    # Minimum similarity for categories
    'min_description_similarity': 50, # Minimum similarity for descriptions
}
```

## Matching Algorithm

### How It Works

1. **Load Data**: Reads all product catalogs from JSON files
2. **For Each Thai Watsadu Product**:
   - Compare against all competitor products
   - Calculate similarity scores for each attribute
   - Apply configured weights to each score
   - Aggregate to overall confidence score (0-100%)
3. **Filter**: Keep only matches above confidence threshold
4. **Price Analysis**: Calculate price differences and statistics
5. **Output**: Generate detailed reports

### Match Score Calculation

```
Overall Score = Σ(Field_Similarity × Field_Weight)

Where:
- Field_Similarity: Fuzzy match score (0-100)
- Field_Weight: Configured weight percentage
```

Example:
```
Product Name Match: 85% × 30% = 25.5 points
Brand Match: 100% × 15% = 15.0 points
Model Match: 80% × 15% = 12.0 points
Category Match: 70% × 10% = 7.0 points
Description Match: 60% × 10% = 6.0 points
Dimensions Match: 90% × 10% = 9.0 points
Material Match: 75% × 5% = 3.75 points
Color Match: 80% × 5% = 4.0 points
─────────────────────────────────────
Overall Score: 82.25%
```

### Dimension Matching

Special handling for dimensions with tolerance:
- Extracts numeric values from dimension strings
- Compares with 5% tolerance (configurable)
- Falls back to fuzzy string matching if extraction fails

Example:
```
"18x2x13 ซม." matches "18x2x13 cm" → 100%
"18x2x13 ซม." matches "18x2x12.8 cm" → 98% (within tolerance)
"18x2x13 ซม." matches "20x2x13 cm" → 85% (one dimension differs)
```

## Output Format

### product_matches.json

Structured JSON with detailed match information:

```json
[
  {
    "thaiwatsadu_product": {
      "name": "Product Name",
      "brand": "Brand",
      "current_price": 100,
      ...
    },
    "matches": [
      {
        "retailer": "HomePro",
        "product": {...},
        "confidence_score": 85.5,
        "price_comparison": {
          "thaiwatsadu_price": 100,
          "competitor_price": 120,
          "price_difference": -20,
          "price_difference_percent": -16.67,
          "cheaper": "thaiwatsadu"
        },
        "field_scores": {
          "product_name": 90,
          "brand": 100,
          "model": 85,
          ...
        }
      }
    ]
  }
]
```

### price_comparison_report.json

Statistical analysis:

```json
{
  "generated_at": "2025-11-07T10:45:58.077748",
  "total_products_analyzed": 5179,
  "total_matches_found": 741,
  "by_retailer": {
    "HomePro": {
      "match_count": 959,
      "cheaper_count": 388,
      "more_expensive_count": 287,
      "avg_price_difference": 65.86
    }
  },
  "price_statistics": {
    "thaiwatsadu_cheaper": 593,
    "thaiwatsadu_more_expensive": 412,
    "thaiwatsadu_same_price": 423
  },
  "top_price_advantages": [...],
  "top_price_disadvantages": [...]
}
```

### price_comparison_summary.txt

Human-readable report with:
- Overall statistics
- Price comparison summary
- Breakdown by retailer
- Top 10 price advantages (where Thai Watsadu is cheaper)
- Top 10 price disadvantages (where Thai Watsadu is more expensive)

## Performance

### Benchmarks
- Processing speed: ~100 products per 15 seconds
- Full catalog (5,179 products): ~13-14 minutes with 70% threshold
- Output file sizes:
  - product_matches.json: ~5.2 MB
  - price_comparison_report.json: ~20 KB
  - price_comparison_summary.txt: ~6.5 KB

### Optimization Tips
1. **Increase threshold**: Higher confidence threshold = fewer comparisons
2. **Enable caching**: Set `PERFORMANCE['enable_caching'] = True`
3. **Limit retailers**: Compare against specific retailers only
4. **Batch processing**: Processes in batches of 100 for progress reporting

## Example Results

From a test run with 70% confidence threshold:

- **Match Rate**: 14.3% (741 of 5,179 products matched)
- **Price Comparison**:
  - Thai Watsadu cheaper: 41.5% of matches
  - Thai Watsadu more expensive: 28.9%
  - Same price: 29.6%

**Top Savings**:
- Thinner Barco AAA: 94.7% cheaper (803 THB savings)
- HACO Flexible Conduit: 88.3% cheaper (702 THB savings)
- SCG 3-way Connector: 88.2% cheaper (48.50 THB savings)

**By Retailer** (Average Price Difference):
- DoHome: -101.11 THB (Thai Watsadu cheaper on average)
- Boonthavorn: -40.39 THB (Thai Watsadu cheaper)
- MegaHome: -13.76 THB (Thai Watsadu cheaper)
- HomePro: +65.86 THB (Thai Watsadu more expensive on average)
- GlobalHouse: +821.88 THB (Thai Watsadu more expensive)

## Troubleshooting

### Common Issues

**"No module named 'rapidfuzz'"**
```bash
pip install rapidfuzz
# or
uv pip install rapidfuzz
```

**"File not found" errors**
- Ensure you're running from the project root directory
- Check that all JSON files exist in `apps/product_master/`

**Low match rate**
- Decrease confidence threshold: `--threshold 50`
- Check that product data quality is good
- Review field weights in configuration

**Slow performance**
- Enable caching in `matching_config.py`
- Increase confidence threshold
- Compare against fewer retailers

**Memory issues with large datasets**
- Process retailers separately
- Increase batch size for less frequent progress updates
- Consider implementing streaming processing

## Development

### Running Tests
```bash
# Validate Python syntax
python3 -m py_compile apps/product_matcher.py
python3 -m py_compile apps/matching_config.py

# Test configuration validation
python3 apps/matching_config.py
```

### Customization

To add a new retailer:

1. Add JSON file to `apps/product_master/`
2. Update `FILE_PATHS` in `matching_config.py`:
```python
FILE_PATHS = {
    'newretailer': 'apps/product_master/newretailer_products.json',
}
```
3. Add to `RETAILERS` list:
```python
RETAILERS = ['HomePro', 'DoHome', 'NewRetailer']
```

## License

Internal use only.

## Support

For issues or questions, please contact the development team.

---

**Last Updated**: 2025-11-07
**Version**: 1.0.0
