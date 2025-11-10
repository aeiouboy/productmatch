# Chore: Generate HTML Report from Product Matching Output

## Metadata
adw_id: `43665b96`
prompt: `Create a script to' /app'  generate the html report from product matching output. IMPORTANT - you need to follow exactly format as sample: '/apps/report/sample_report/sample-report.html'`

## Chore Description
Create a Python script that generates an HTML report from the product matching output JSON file. The report must follow the exact format and styling of the sample report located at `/apps/report/sample_report/sample-report.html`. The report will display Thai Watsadu products as the base reference and show price comparisons across all competitor retailers in a comprehensive table format, organized by product categories.

The HTML report should include:
- Header with title, timestamp, and report metadata
- Summary statistics (total products, categories, retailers)
- Interactive table of contents with category navigation
- Product comparison tables organized by category
- Price cells showing Thai Watsadu as the primary reference column
- Competitor prices with savings/extra cost badges
- "Not found" indicators for products without matches
- Responsive design matching the sample's professional styling

## Relevant Files

### Existing Files
- `apps/report/sample_report/sample-report.html` - Sample HTML report format to replicate (REFERENCE FORMAT)
- `apps/output/product_matches.json` - Product matching results to be visualized
- `apps/output/price_comparison_report.json` - Price comparison statistics
- `apps/product_matcher.py` - Product matching script (for understanding data structure)
- `apps/matching_config.py` - Configuration settings including retailers list
- `apps/product_master/thaiwatsadu_products.json` - Thai Watsadu product data
- `apps/product_master/homepro_products.json` - HomePro product data
- `apps/product_master/dohome_products.json` - DoHome product data
- `apps/product_master/boonthavorn_products.json` - Boonthavorn product data
- `apps/product_master/globalhouse_products.json` - GlobalHouse product data
- `apps/product_master/megahome_products.json` - MegaHome product data

### New Files
- `apps/report/generate_html_report.py` - Main HTML report generator script
- `apps/output/product_comparison_report.html` - Generated HTML report output

## Step by Step Tasks
IMPORTANT: Execute every step in order, top to bottom.

### 1. Analyze Sample HTML Structure
- Read and analyze the sample HTML report at `apps/report/sample_report/sample-report.html`
- Identify key components: header, statistics grid, table of contents, category sections, table structure
- Extract the complete CSS styling from the sample
- Note the table column structure: Product Name, Thai Watsadu (primary), then all retailers
- Understand the pricing cell format with badges for savings/extra costs

### 2. Load and Analyze Product Matching Data
- Read `apps/output/product_matches.json` to understand the data structure
- Parse the Thai Watsadu products and their matches across retailers
- Extract product categories for organizing the report
- Create data structures to organize products by category
- Map retailer names to ensure consistency with the report format

### 3. Create HTML Report Generator Script
- Create `apps/report/generate_html_report.py` as the main script
- Implement function to load product matching JSON data
- Implement function to extract CSS styles matching the sample exactly
- Create HTML document structure (DOCTYPE, html, head, body)
- Add meta tags and title matching the sample format

### 4. Generate Report Header and Statistics
- Create report header with title "P2SPY Product Comparison Report" (or similar)
- Add generation timestamp in the format shown in sample
- Add info box explaining the report purpose and data source
- Calculate and display statistics:
  - Total products count
  - Number of product categories
  - Number of retailers compared
- Use the same gradient styling for stat cards as in the sample

### 5. Build Table of Contents
- Extract all unique product categories from the data
- Count products per category
- Generate clickable navigation links to category sections
- Create category ID anchors (sanitized category names)
- Style the TOC exactly as in the sample with grid layout

### 6. Generate Product Comparison Tables
- For each category, create a separate section with table
- Build table header with columns:
  - Product Name (first column, sticky)
  - Thai Watsadu (primary column with special styling)
  - All retailers in consistent order (matching sample)
- Populate table rows with:
  - Product name, brand, SKU in first column
  - Thai Watsadu price in primary cell with link
  - Competitor prices or "Not found" for each retailer
  - Price badges showing savings or extra costs
  - Product links to original retailer pages

### 7. Implement Price Comparison Logic
- For each product, compare Thai Watsadu price with competitor prices
- Calculate price differences (absolute and percentage)
- Generate appropriate badges:
  - Green "save" badge when competitor is more expensive
  - Red "more" badge when competitor is cheaper
  - No badge when prices are equal or no match exists
- Format prices with Thai Baht symbol (฿)
- Handle missing prices gracefully

### 8. Apply Exact Styling from Sample
- Copy CSS styles exactly from the sample HTML
- Ensure table styling matches: sticky headers, sticky first column
- Apply primary cell highlighting for Thai Watsadu column
- Add hover effects and responsive design
- Include savings badge styling (green/red)
- Ensure proper table scrolling for large datasets

### 9. Add Command Line Interface
- Implement argparse for command-line options
- Add parameters:
  - `--input`: Path to product matches JSON (default: apps/output/product_matches.json)
  - `--output`: Path for generated HTML (default: apps/output/product_comparison_report.html)
  - `--title`: Custom report title
  - `--verbose`: Enable verbose logging
- Add progress indicators for report generation
- Include error handling for missing files

### 10. Test Report Generation
- Run the script on the actual product matching output
- Verify HTML is valid and renders correctly in browsers
- Check that all categories are included
- Verify price calculations and badges are correct
- Test table scrolling and sticky columns functionality
- Ensure Thai language text displays properly (UTF-8 encoding)

### 11. Add Documentation
- Add comprehensive docstrings to all functions
- Document the report structure and format
- Include usage examples in script header
- Add inline comments explaining key logic sections
- Document any assumptions or data requirements

### 12. Validate Complete Workflow
- Run the full report generation process
- Open generated HTML in multiple browsers (Chrome, Firefox, Safari)
- Verify visual styling matches the sample report
- Check responsive design on different screen sizes
- Validate all links work correctly
- Ensure report can handle large datasets efficiently

## Validation Commands
Execute these commands to validate the chore is complete:

- `python3 -m py_compile apps/report/generate_html_report.py` - Verify Python syntax
- `cd /Users/tachongrak/Projects/productmatch && python3 apps/report/generate_html_report.py --help` - Test CLI interface
- `cd /Users/tachongrak/Projects/productmatch && python3 apps/report/generate_html_report.py` - Generate HTML report
- `ls -lh apps/output/product_comparison_report.html` - Verify HTML file was created
- `file apps/output/product_comparison_report.html` - Verify file is HTML/text
- `grep -c "<tr>" apps/output/product_comparison_report.html` - Count table rows (should be > 0)
- `grep -c "Thai Watsadu" apps/output/product_comparison_report.html` - Verify content exists
- `open apps/output/product_comparison_report.html` - Open in default browser (macOS)
- `python3 -c "with open('apps/output/product_comparison_report.html') as f: content=f.read(); print('HTML valid' if '<!DOCTYPE html>' in content and '</html>' in content else 'Invalid HTML')"` - Validate HTML structure

## Notes
- The sample report is very large (21.8MB), indicating it contains extensive product data
- Must handle Thai language text with proper UTF-8 encoding throughout
- The sample uses sticky positioning for first column and header - ensure this works across browsers
- Price badges should use the exact color scheme from sample (green for savings, red for extra cost)
- Table should be scrollable horizontally for many retailer columns
- The primary column (Thai Watsadu) uses special gradient styling - replicate exactly
- Consider performance optimization for large datasets (thousands of products)
- The sample report shows "Not found" for missing matches - implement this gracefully
- Retailer column order should be consistent throughout the report
- Category navigation should use URL anchors (# links) for smooth scrolling
- Some products may not have matches across all retailers - handle empty cells properly
- The report should be self-contained (inline CSS, no external dependencies)
- Consider adding a print stylesheet for PDF generation
- Ensure the generated HTML file size is reasonable (compress if needed)
