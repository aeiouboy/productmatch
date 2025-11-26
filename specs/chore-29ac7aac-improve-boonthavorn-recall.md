# Chore: Improve Boonthavorn Recall from 78% to 90%+

## Metadata
adw_id: `29ac7aac`
prompt: `Improve Boonthavorn recall from 78% to 90%+ based on deep analysis findings:

ROOT CAUSES IDENTIFIED:
1. too_low_similarity_for_validation threshold (35%) rejecting valid matches at 21-33%
2. Thai↔English brand mismatch: 'จระเข้' vs 'JORAKAY' = 0% brand similarity
3. LLM rejecting obvious matches even with 80-93% similarity (Yale lock 93.8%, BOSCH drill 89.1%)
4. incompatible_product_types false positive (HAFELE sliding door kit rejected incorrectly)

FIXES NEEDED IN adw_e2e_auto_matcher.py:

1. Lower too_low_similarity_for_validation from 35% to 20%
   - Find: too_low_similarity_for_validation = 35 (or similar)
   - Change to: 20

2. Add Thai↔English brand mapping dictionary:
   THAI_ENGLISH_BRAND_MAP = {
       'จระเข้': 'JORAKAY',
       'ตราเพชร': 'DIAMOND',
       'ช้างแดง': 'RED ELEPHANT',
   }
   - Use this mapping in brand comparison logic

3. Fix LLM validation to accept high-similarity matches (>80%):
   - If overall_similarity >= 80%, be more lenient in LLM prompt or auto-accept
   - Add rule: if brand_sim >= 80% AND name_sim >= 80% → likely match

4. Review incompatible_product_types rule:
   - Make it less aggressive OR only apply when similarity < 50%
   - Product #1 HAFELE was incorrectly rejected despite 100% similarity

VALIDATION:
After changes, re-run: uv run adws/adw_e2e_auto_matcher.py --retailers Boonthavorn --use-cleaned-gt --max-products 50
Target: Recall should improve from 78% to 85%+`

## Chore Description

Improve Boonthavorn recall from 78% to 90%+ by addressing four critical issues identified through deep failure analysis:

1. **Too restrictive similarity threshold** - The current 25% threshold for `too_low_similarity_for_validation` is still rejecting valid matches that score 21-33% similarity. These are borderline cases where the LLM could make correct determinations if given the chance.

2. **Thai-English brand name mismatch** - Thai brand names like 'จระเข้' (crocodile) don't match their English equivalents 'JORAKAY', resulting in 0% brand similarity even when they're the same brand. This is a known issue in Thai retail where brands use both Thai and English names interchangeably.

3. **LLM over-rejecting high-similarity matches** - The LLM is rejecting obvious matches even when they have 80-93% similarity scores (e.g., Yale lock at 93.8%, BOSCH drill at 89.1%). These should either auto-accept or have the LLM prompt adjusted to be more lenient for high-similarity candidates.

4. **False positives from incompatible_product_types rule** - The category incompatibility check is incorrectly rejecting valid matches like HAFELE sliding door kit despite 100% similarity. This rule needs to be less aggressive or only apply when there's genuine ambiguity (lower similarity scores).

## Relevant Files

- `adws/adw_e2e_auto_matcher.py` (lines 1150-1350) - Contains the auto-validation logic with all four identified issues:
  - Line 1164: Current threshold of 25% for `too_low_similarity_for_validation`
  - Lines 672-680: Brand similarity calculation that needs Thai-English mapping
  - Lines 1056-1063: `INCOMPATIBLE_CATEGORY_PAIRS` definition
  - Lines 1174-1195: Incompatible product types rejection logic
  - Lines 1259-1344: Auto-accept rules that need high-similarity auto-accept
  - Lines 1493-1642: LLM validation prompt that needs leniency instructions

- `apps/matching_config.py` - Configuration file where we might add the Thai-English brand mapping constants

### New Files

- None required - all changes are modifications to existing files

## Step by Step Tasks

IMPORTANT: Execute every step in order, top to bottom.

### 1. Lower too_low_similarity_for_validation Threshold

- Read `adws/adw_e2e_auto_matcher.py` around line 1164 to verify current threshold value
- Change the threshold from 25% to 20% to allow more borderline candidates to reach LLM validation
- Update the comment to explain the rationale: "Lowered to 20% to capture valid Boonthavorn matches that score 21-33%"

### 2. Add Thai-English Brand Mapping Dictionary

- Add a new constant `THAI_ENGLISH_BRAND_MAP` near the top of `adws/adw_e2e_auto_matcher.py` (after imports, around line 100-140)
- Define the mapping dictionary with initial brand pairs:
  ```python
  # Thai-English brand name mappings for Thai retail
  # Addresses issue where Thai brands use both Thai and English names
  THAI_ENGLISH_BRAND_MAP = {
      'จระเข้': 'JORAKAY',
      'ตราเพชร': 'DIAMOND',
      'ช้างแดง': 'RED ELEPHANT',
      # Add more mappings as identified
  }
  ```
- Create a helper function `_normalize_brand_with_thai_mapping(brand: str) -> str` that:
  - Takes a brand name (Thai or English)
  - Checks if it exists in the mapping dictionary (as key or value)
  - Returns the normalized form (prefer English for consistency)
  - Returns original brand if no mapping found
- Update the brand similarity calculation (around line 676) to use this new normalization function
- Apply normalization to both `brand1` and `brand2` before computing similarity

### 3. Add High-Similarity Auto-Accept Rule

- Add a new auto-accept rule in the auto-validation logic (around line 1260, before existing rules)
- Insert **Rule 0: VERY HIGH overall similarity** with these conditions:
  - `overall_similarity >= 80` AND `brand_sim >= 80` AND `name_sim >= 80`
  - Accept with `confidence: 0.88`
  - Reasoning: "very_high_similarity_across_all_metrics"
- This catches the Yale lock (93.8%) and BOSCH drill (89.1%) cases that were incorrectly rejected
- Position this rule BEFORE other rules so it takes precedence

### 4. Make incompatible_product_types Rule Less Aggressive

- Locate the incompatible product types check (lines 1174-1195)
- Add an additional condition to only apply this rule when overall similarity is uncertain (< 60%)
- Modify the logic:
  ```python
  # Only apply incompatible category check if overall similarity is uncertain
  # This prevents false rejections of high-quality matches with minor category mismatches
  if overall_sim < 60 and is_incompatible_pair:
      # ... existing rejection logic
  ```
- Add comment explaining: "Category incompatibility only matters when overall similarity is low. High-similarity matches (60%+) should proceed to LLM validation even with category mismatches."

### 5. Update LLM Prompt for High-Similarity Leniency

- Locate the `_format_batch_prompt` function (line 1493)
- Update the "When in doubt" section (around line 1509) to be more specific about high-similarity matches
- Change the instruction to:
  ```
  **When in doubt:**
  - For candidates with 80%+ overall similarity, favor `is_match: true` unless there are clear contradictions
  - For high-quality candidates (90%+ brand similarity, <20% price difference), mark as `is_match: true` with lower confidence (0.5-0.7) rather than rejecting
  - For candidates with 60-80% similarity, evaluate carefully but be lenient on minor variations
  ```

### 6. Validate Changes with Boonthavorn Test Run

- Run the validation command: `uv run adws/adw_e2e_auto_matcher.py --retailers Boonthavorn --use-cleaned-gt --max-products 50 --verbose`
- Capture the output metrics focusing on:
  - Recall percentage (target: 85%+)
  - Precision percentage (should not drop below 30%)
  - Number of matches by rejection reason
  - Specific product matches that were previously failing
- Compare against baseline (78% recall) to verify improvement
- If recall is still below 85%, analyze remaining failures and iterate on thresholds

## Validation Commands

Execute these commands to validate the chore is complete:

- `python3 -m py_compile adws/adw_e2e_auto_matcher.py` - Verify Python syntax is valid
- `uv run adws/adw_e2e_auto_matcher.py --retailers Boonthavorn --use-cleaned-gt --max-products 50 --verbose` - Run full Boonthavorn test (target: 85%+ recall)
- `uv run adws/adw_e2e_auto_matcher.py --retailers Boonthavorn --max-products 10 --dry-run` - Quick smoke test to verify no crashes
- `grep -n "too_low_similarity_for_validation.*20" adws/adw_e2e_auto_matcher.py` - Verify threshold was lowered to 20
- `grep -n "THAI_ENGLISH_BRAND_MAP" adws/adw_e2e_auto_matcher.py` - Verify brand mapping was added
- `grep -n "very_high_similarity_across_all_metrics" adws/adw_e2e_auto_matcher.py` - Verify new auto-accept rule was added

## Notes

**Expected Impact:**
- Threshold reduction (35% → 20%): +3-5% recall
- Thai-English brand mapping: +2-4% recall
- High-similarity auto-accept: +4-6% recall
- Less aggressive category check: +1-2% recall
- **Total expected improvement: +10-17% recall (78% → 88-95%)**

**Risk Mitigation:**
- High-similarity auto-accept rule has high threshold (80%+) to maintain precision
- Category incompatibility check still applies for uncertain matches (< 60%)
- LLM prompt improvements provide guidance without forcing decisions
- All changes are conservative and data-driven based on actual failure analysis

**Future Enhancements:**
- Expand `THAI_ENGLISH_BRAND_MAP` as more Thai-English brand pairs are identified
- Consider dynamic brand name detection using transliteration libraries
- Add unit tests for the new `_normalize_brand_with_thai_mapping` function
- Monitor false positive rate to ensure precision doesn't degrade
