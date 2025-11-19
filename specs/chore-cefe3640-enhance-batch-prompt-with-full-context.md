# Chore: Enhance Batch Prompt with Full Product Context

## Metadata
adw_id: `cefe3640`
prompt: `Update _format_batch_prompt in adw_e2e_auto_matcher.py to include full description (not truncated), dimensions, material, color, volume, normalized attributes (brand_norm, model_norm, size_norm, material_norm, color_norm), and images (up to 5). Current line 733 truncates description to 200 chars - remove truncation. Add new sections after description: 1) Specifications section with dimensions/material/color/volume, 2) Normalized Attributes section with all *_norm fields from product, 3) Images section listing image URLs. This will use 80-100% of context window instead of current 40% and improve LLM recall significantly.`

## Chore Description

The current `_format_batch_prompt` function in `adw_e2e_auto_matcher.py` (line 709-758) provides minimal product information to the LLM validator, using only ~40% of the available context window. This limits the LLM's ability to accurately validate product matches.

This chore will enhance the prompt formatting to include:
1. **Full description** - Remove 200-character truncation on line 733
2. **Specifications section** - Add dimensions, material, color, volume fields
3. **Normalized attributes** - Add brand_norm, model_norm, size_norm, material_norm, color_norm (if available)
4. **Images section** - List image URLs (up to 5 images)

The enhanced prompt will utilize 80-100% of the context window, providing the LLM with comprehensive product information for better matching decisions and significantly improved recall.

## Relevant Files

- **adws/adw_e2e_auto_matcher.py** (lines 709-758) - Contains the `_format_batch_prompt` function to be modified. This is the main file requiring changes.
- **apps/text_normalizer.py** - Provides normalization functions like `extract_brand_model_specs()` that create normalized attributes. Reference for understanding normalized field structure.
- **apps/product_master/*.json** - Product data files showing the available fields: name, description, brand, model, category, dimensions, material, color, volume, images array, etc.
- **apps/matching_config.py** - Configuration showing which fields are used in matching (MATCHING_WEIGHTS). Reference for understanding field importance.

## Step by Step Tasks

### 1. Remove Description Truncation
- Locate line 733 in `adw_e2e_auto_matcher.py`: `output += f"**Description:** {product.get('description', 'N/A')[:200]}...\n\n"`
- Remove the `[:200]...` truncation to show full description
- Change to: `output += f"**Description:** {product.get('description', 'N/A')}\n\n"`

### 2. Add Specifications Section for Source Product
- After the description line (~line 733), add a new "Specifications" section
- Include dimensions, material, color, and volume fields from the product dictionary
- Format as a subsection with proper markdown headers
- Handle missing/null values gracefully with 'N/A' or skip if not available
- Example format:
  ```markdown
  **Specifications:**
  - Dimensions: 18x2x13 ซม.
  - Material: วัสดุคุณภาพสูง
  - Color: สีเงิน
  - Volume: 10 นิ้ว
  ```

### 3. Add Normalized Attributes Section for Source Product
- After the specifications section, add a "Normalized Attributes" section
- Extract normalized fields from the product dictionary (brand_norm, model_norm, size_norm, material_norm, color_norm)
- These fields may be computed on-the-fly using `text_normalizer.py` functions if not already in the product dict
- Only include fields that have values (skip if None/empty)
- Format as a subsection showing the normalized/extracted values
- Example format:
  ```markdown
  **Normalized Attributes:**
  - Brand (normalized): SOLO
  - Model (normalized): 2000
  - Size (normalized): 10 inch / 254 mm
  ```

### 4. Add Images Section for Source Product
- After the normalized attributes section, add an "Images" section
- List image URLs from the product's `images` array
- Limit to first 5 images to avoid excessive token usage
- Format as a numbered or bulleted list
- Example format:
  ```markdown
  **Images:** (5 images)
  1. https://www.thaiwatsadu.com/_next/image?url=...
  2. https://www.thaiwatsadu.com/_next/image?url=...
  (... up to 5)
  ```

### 5. Add Specifications Section for Candidate Products
- In the candidate loop (starting ~line 741), add the same specifications section
- Include dimensions, material, color, volume for each candidate
- Place after the existing candidate fields (price, similarity, price diff)
- Use same formatting as source product specifications

### 6. Add Normalized Attributes Section for Candidate Products
- Add normalized attributes section for each candidate
- Extract/show brand_norm, model_norm, size_norm, material_norm, color_norm
- Place after candidate specifications section
- Use same formatting as source product normalized attributes

### 7. Add Images Section for Candidate Products
- Add images section for each candidate showing up to 5 image URLs
- Place after candidate normalized attributes section
- Use same formatting as source product images

### 8. Import Required Normalization Functions
- At the top of the file, check if `text_normalizer` functions are imported
- If normalized attributes need to be computed on-the-fly, import:
  - `extract_brand_model_specs` for extracting brand/model
  - `normalize_units_comprehensive` for normalizing sizes
  - Other relevant functions as needed
- Add imports near the other app imports (around line 30-60)

### 9. Test the Enhanced Prompt
- Run a small test batch with the enhanced prompt format
- Verify the prompt output includes all new sections
- Check token usage to confirm 80-100% context window utilization
- Ensure JSON response parsing still works correctly

### 10. Validate the Changes
- Run syntax check to ensure code compiles
- Test with a few sample products to verify output format
- Confirm all sections render correctly with both populated and missing fields
- Check that the LLM can still parse the validation JSON response

## Validation Commands

Execute these commands to validate the chore is complete:

```bash
# Syntax check
python3 -m py_compile adws/adw_e2e_auto_matcher.py

# Test with a small batch (dry run)
./adws/adw_e2e_auto_matcher.py --max-products 5 --verbose

# Verify enhanced prompt output (check logs for full descriptions, specs, images)
# Look for "Specifications:", "Normalized Attributes:", and "Images:" sections in validation prompts

# Run unit tests if available
pytest tests/unit/ -v -k matcher
```

## Notes

### Implementation Considerations

1. **Normalized Attributes Availability**: The product dictionaries from JSON files may not have pre-computed normalized fields (`brand_norm`, etc.). These may need to be computed on-the-fly using `text_normalizer.py` functions like:
   - `extract_brand_model_specs(product['name'])` for brand/model extraction
   - `normalize_units_comprehensive()` for size normalization
   - Check if products already have these fields, otherwise compute them

2. **Handling Missing Data**: Not all products have complete data:
   - `dimensions`, `material`, `color`, `volume` may be `null` or missing
   - Image arrays may be empty or have fewer than 5 images
   - Use `.get()` with defaults and conditional formatting to handle gracefully

3. **Token Usage**: The goal is to use 80-100% of context window:
   - Current format uses ~40% (truncated description, minimal fields)
   - Full description + specs + normalized + images should reach target
   - Monitor actual token usage during testing
   - May need to adjust image count (5 URLs is ~500 chars each)

4. **Formatting Consistency**: Maintain consistent markdown formatting:
   - Use `**Bold:**` for field labels
   - Use bullet points or numbered lists for multi-line data
   - Keep spacing consistent with existing format
   - Ensure proper line breaks between sections

5. **Performance Impact**: Adding more context will:
   - Increase token usage per batch (expected and desired)
   - Potentially improve LLM accuracy significantly
   - May slightly increase API costs
   - Should result in better recall and precision

6. **Backward Compatibility**: The JSON response format should remain unchanged:
   - LLM still returns `{"is_match": bool, "confidence": float, "reasoning": str}`
   - Only the input prompt is enhanced, not the expected output structure
   - Existing validation parsing code should continue to work
