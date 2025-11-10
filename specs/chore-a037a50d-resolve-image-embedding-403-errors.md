# Chore: Resolve Image Embedding 403 Errors

## Metadata
adw_id: `a037a50d`
prompt: `Resolve: 1. 403 errors: Rate limiting or anti-bot detection kicking in for some requests
  2. 200 success: Other requests getting through successfully
  3. Cached: Previously successful embeddings being reused`

## Chore Description
The image embedding generation system is experiencing intermittent 403 Forbidden errors when fetching product images from retailer websites. This indicates that some requests are being blocked by anti-bot protection or rate limiting, while others succeed. The system is already using cached embeddings for previously successful fetches, but new image requests are failing at an unacceptable rate.

**Current State:**
- Some image fetches return 403 Forbidden errors (rate limiting/anti-bot detection)
- Other fetches return 200 Success and work properly
- Cached embeddings are being reused successfully
- The existing implementation in `apps/image_utils.py` already includes:
  - HTTP headers with User-Agent, Referer, and browser-like headers
  - Exponential backoff retry logic (3 attempts)
  - Rate limiting with token bucket algorithm
  - Proper error handling and logging

**Analysis:**
Based on code review, the infrastructure for handling 403 errors is largely in place. The issue is likely:
1. Rate limits are too aggressive (current default: 5 req/s may be too high)
2. Some retailers have stricter anti-bot detection requiring more realistic behavior
3. Retry logic doesn't retry 403 errors (by design, but may need to change)
4. Need per-domain configuration for different retailers

**Desired State:**
- Reduce global rate limit to more conservative value (2-3 req/s)
- Add per-domain rate limits for known problematic retailers
- Optionally retry 403 errors with longer backoff delays
- Add configuration for fallback modes when images consistently fail
- Monitor and log 403 error rates for debugging

## Relevant Files
Use these files to complete the chore:

- `apps/image_utils.py` - Image fetching with rate limiting and retry logic; needs rate limit tuning and 403 retry handling (lines 19-219)
- `apps/image_matcher.py` - CLIP image matcher; needs better error tracking for 403 vs other errors (lines 149-204)
- `apps/matching_config.py` - Image matching configuration; needs per-domain rate limits and retry configuration
- `apps/database/embedding_generator.py` - Embedding generator; already handles failures gracefully but needs better logging
- `apps/database/database_config.py` - Database config with IMAGE_EMBEDDING_FALLBACK_MODE; may need additional options
- `apps/database/product_ingestion.py` - Product ingestion script; needs to report 403 error statistics

## Step by Step Tasks
IMPORTANT: Execute every step in order, top to bottom.

### 1. Tune Global Rate Limits to Conservative Values
- Update `ImageFetchRateLimiter` default in `apps/image_utils.py`:
  - Change default `max_requests_per_second` from 5.0 to 2.0 (more conservative)
  - Add logging when rate limiter is initialized with current settings
- Update `get_rate_limiter()` to log rate limiting configuration on first use
- Test that rate limiting still works correctly with lower limit

### 2. Add Per-Domain Rate Limit Configuration
- Update `IMAGE_MATCHING_CONFIG` in `apps/matching_config.py`:
  - Add `per_domain_limits` dictionary with known problematic domains:
    - HomePro: 1.5 req/s
    - DoHome: 1.5 req/s
    - BoonThavorn: 2.0 req/s
    - GlobalHouse: 1.0 req/s (most problematic based on prior research)
    - MegaHome: 2.0 req/s
    - ThaiWatsadu: 3.0 req/s (source, typically more permissive)
  - Add comments explaining why different retailers have different limits
- Update `CLIPImageMatcher.__init__()` in `apps/image_matcher.py` to pass per-domain limits to rate limiter
- Verify rate limiter respects per-domain limits by checking logs

### 3. Add Configuration for 403 Retry Behavior
- Update `IMAGE_MATCHING_CONFIG` in `apps/matching_config.py`:
  - Add `retry_403_errors` boolean flag (default: True)
  - Add `retry_403_delay` float value (default: 5.0 seconds - longer than normal retries)
  - Add `max_403_retries` integer (default: 2 - fewer retries than other errors)
  - Document that 403 retries use longer delays to avoid triggering bans
- Update `fetch_image()` in `apps/image_utils.py`:
  - Accept `retry_403_errors` parameter from config
  - When encountering 403 error and `retry_403_errors=True`, retry with longer delay
  - Use exponential backoff starting from `retry_403_delay` (5s, 10s, 20s)
  - Log 403 retry attempts separately from other retries
  - Still don't retry 404 errors

### 4. Enhance Error Tracking and Statistics
- Update `CLIPImageMatcher.batch_extract_embeddings()` in `apps/image_matcher.py`:
  - Add detailed error categorization including 403 errors specifically
  - Track error stats: `timeout`, `http_403`, `http_404`, `http_other`, `invalid_image`, `other`
  - Log summary with breakdown by error type: "403 Forbidden: X, Timeout: Y, Other: Z"
  - Add method `get_error_stats()` to return accumulated statistics
- Update `EmbeddingGenerator.generate_batch_image_embeddings()` in `apps/database/embedding_generator.py`:
  - Call `image_matcher.batch_extract_embeddings()` and capture error stats
  - Log error statistics with breakdown by type
  - If 403 error rate > 30%, log warning suggesting rate limit adjustments

### 5. Add Fallback Mode for Persistent 403 Errors
- Update `DATABASE_CONFIG.IMAGE_EMBEDDING_FALLBACK_MODE` documentation in `apps/database/database_config.py`:
  - Current modes: "skip", "cache_only", "best_effort"
  - Add detailed description of when each mode is appropriate
  - Add recommendation: use "cache_only" when 403 error rate is consistently high
- Update `EmbeddingGenerator.generate_batch_image_embeddings()` to respect "cache_only" mode:
  - When mode is "cache_only", skip fetching new images entirely
  - Only return embeddings that exist in cache
  - Log clearly: "Image embedding mode: cache_only (skipping new fetches)"
- Add validation to ensure mode is one of the allowed values

### 6. Improve Logging and Observability
- Add detailed logging throughout image fetching pipeline:
  - Log rate limiter initialization with current settings
  - Log per-domain rate limits when applied
  - Log when 403 errors occur with URL domain (truncated for privacy)
  - Log retry attempts specifically for 403 errors
  - Log final statistics: success rate, 403 rate, other error rates
- Update `product_ingestion.py` to display 403 error statistics in final report:
  - Show: "Image embeddings: X/Y successful (Z% success rate)"
  - Show: "403 Forbidden errors: N (M% of failures)"
  - Show: "Cached embeddings reused: P"

### 7. Add Configuration Examples and Documentation
- Update `apps/matching_config.py` with comprehensive documentation:
  - Add comments explaining rate limiting strategy
  - Document per-domain limits and rationale
  - Provide examples for different scenarios:
    - Development: higher limits for faster testing
    - Production: conservative limits to avoid bans
    - Problematic retailers: very low limits
  - Explain 403 retry behavior and when to disable it
- Add inline documentation to `IMAGE_EMBEDDING_FALLBACK_MODE` explaining when to use each mode

### 8. Test Rate Limiting and 403 Handling
- Run product ingestion with verbose logging to verify rate limiting:
  - `python3 apps/database/product_ingestion.py --dry-run --verbose --retailers thaiwatsadu`
  - Check logs for rate limiter initialization
  - Verify per-domain limits are being applied
- Test 403 retry behavior by temporarily lowering rate limits to trigger 403s:
  - Set global limit to 0.5 req/s
  - Verify retries happen with longer delays
  - Verify 403 statistics are logged correctly
- Test cache_only fallback mode:
  - Set `IMAGE_EMBEDDING_FALLBACK_MODE="cache_only"` in config
  - Verify no new image fetches occur
  - Verify only cached embeddings are used

### 9. Validate Changes and Monitor Error Rates
- Run full ingestion with conservative rate limits:
  - `python3 apps/database/product_ingestion.py --verbose`
  - Monitor 403 error rate - target: < 5% of requests
  - Monitor success rate - target: > 80% for new images
  - Check that cached embeddings are being reused
- If 403 rate remains high, further reduce rate limits in configuration
- Document observed error rates and recommended settings in code comments

## Validation Commands
Execute these commands to validate the chore is complete:

- `python3 -m py_compile apps/image_utils.py` - Verify syntax of updated image utilities
- `python3 -m py_compile apps/image_matcher.py` - Verify syntax of updated image matcher
- `python3 -m py_compile apps/matching_config.py` - Verify syntax of updated configuration
- `python3 -m py_compile apps/database/embedding_generator.py` - Verify syntax of embedding generator
- `python3 apps/image_utils.py` - Run image utilities test (if present)
- `python3 apps/image_matcher.py` - Test CLIP matcher initialization
- `grep -r "per_domain_limits" apps/matching_config.py` - Verify per-domain limits are configured
- `grep -r "retry_403" apps/matching_config.py` - Verify 403 retry configuration exists
- `grep -r "http_403" apps/image_matcher.py` - Verify 403 error tracking is implemented
- `python3 apps/database/product_ingestion.py --dry-run --retailers thaiwatsadu --verbose` - Test with single retailer (dry run)

## Notes

**Root Cause Analysis:**
The existing implementation already has good infrastructure (rate limiting, retry logic, headers). The issue is likely configuration-related:
1. Default rate limit (5 req/s) is too aggressive for some retailers
2. 403 errors are not being retried (by design, to avoid bans)
3. No per-domain configuration for different retailer tolerances
4. Insufficient observability to diagnose which domains are problematic

**Strategy:**
This plan focuses on **configuration tuning** rather than infrastructure changes:
1. Lower default rate limits (80% reduction: 5 → 2 req/s)
2. Add per-domain limits based on retailer-specific analysis
3. Optionally retry 403 errors with very long delays (5-20s)
4. Improve error tracking to identify problematic domains
5. Provide clear configuration options for different scenarios

**Expected Outcomes:**
- 403 error rate should drop from current level to < 5%
- Success rate for new image fetches should reach > 80%
- Cached embeddings continue to work at 100%
- Clear visibility into which retailers are problematic
- Easy configuration tuning without code changes

**Fallback Options:**
If 403 errors persist even with conservative rate limits:
1. Use `IMAGE_EMBEDDING_FALLBACK_MODE="cache_only"` to only use cached images
2. Set `ENABLE_IMAGE_EMBEDDINGS=False` to disable image embeddings entirely
3. Consider browser automation (Playwright) for specific problematic retailers (not implemented in this chore)

**Performance Impact:**
- Slower image fetching due to lower rate limits (intentional)
- 2 req/s means ~1,000 images take ~8 minutes (vs ~3 minutes at 5 req/s)
- This is acceptable trade-off to avoid bans and ensure reliability
- Cached embeddings mitigate this on subsequent runs

**Testing Strategy:**
- Test with dry-run first to avoid database writes
- Test with single retailer before processing all
- Monitor logs closely for 403 patterns
- Adjust per-domain limits based on observed behavior
- Document optimal settings for future reference
