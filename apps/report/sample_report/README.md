# Sample Reports

This directory contains HTML comparison reports for the P2SPY product matching system.

## Files

### only_supabase.html

**Description:** Product comparison report showing **only Supabase retailers**

**Format:** Same as `sample-report.html` but filtered to show only the 5 retailers in Supabase database

**Columns:**
1. **Product Name** - Thai Watsadu product details
2. **🏪 Thai Watsadu** (Base Reference) - Reference price
3. **Boonthavorn** - Competitor prices
4. **DoHome** - Competitor prices
5. **GlobalHouse** - Competitor prices
6. **HomePro** - Competitor prices
7. **MegaHome** - Competitor prices

**Statistics:**
- Total Products: 5,179 (Thai Watsadu)
- Matched Products: 1,507 (29.1%)
- Unmatched Products: 3,672 (70.9%)
- Categories: 378
- File Size: 6.0 MB

**Data Sources:**
- Thai Watsadu: `apps/product_master/thaiwatsadu_products.json`
- Matches: `apps/output/product_matches.json` (fuzzy baseline)
- Retailers: Filtered to match `test_awnser_supabase.json` retailers only

**View Report:**
```bash
open apps/report/sample_report/only_supabase.html
```

**Generation Command:**
```bash
python3 apps/report/generate_supabase_only_report.py --verbose
```

---

### sample-report.html

**Description:** Original sample report showing all 14 retailers

**Retailers:** BigC, Boonthavorn, Central, DoHome, Global House, HomePro, HomeOne, Index Living Mall, Lazada, Lotus's, Makro Pro, Mega Home, Shopee, Tops

**Statistics:**
- Total Products: 6,312
- Categories: 9

---

## Differences

| Feature | sample-report.html | only_supabase.html |
|---------|-------------------|-------------------|
| **Retailers** | 14 retailers | 5 retailers (Supabase only) |
| **Products** | 6,312 | 5,179 |
| **Categories** | 9 | 378 |
| **Data Source** | Legacy data | Current product master |
| **Match Method** | Unknown | Fuzzy baseline (F1: 23.95%) |
| **File Size** | Varies | 6.0 MB |

## Report Features

Both reports include:
- ✅ Thai Watsadu as base reference (first column)
- ✅ Price comparison across retailers
- ✅ Savings badges (green = cheaper, red = more expensive)
- ✅ Match confidence scores
- ✅ Direct links to product pages
- ✅ Category-based organization
- ✅ Table of contents
- ✅ Responsive design

## Notes

- The `only_supabase.html` report uses **fuzzy matching** (baseline, F1: ~24%)
- To generate a report with **hybrid vector matching** (target F1: 45-50%), you need to:
  1. Fix the vector search bug
  2. Run batch hybrid matcher
  3. Regenerate the report with new matches

## Future Improvements

- [ ] Generate report with hybrid vector + fuzzy matching
- [ ] Add LLM-validated matches
- [ ] Include multi-modal (image + text) match scores
- [ ] Add retailer-specific performance metrics
