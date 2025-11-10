# Chore: Fix Image Embedding Download Failures

## Metadata
adw_id: `52cdd3a6`
prompt: `Image embeddings fail, we need to improve any of these or all: 1. Add proper headers (User-Agent, Referer)
  2. Use direct PIM URLs (bypass Next.js proxy)
  3. Add rate limiting (avoid triggering anti-bot)
  4. Use browser automation (Playwright/Selenium)
  5. Skip image embeddings (text-only is already very powerful)`

## Chore Description
The image embedding generation is failing when fetching product images from retailer websites. This prevents the system from generating CLIP-based visual embeddings that could improve product matching accuracy. The current implementation in `apps/image_utils.py` uses basic `requests.get()` without proper headers or anti-bot protection, causing image fetches to fail.

This chore will implement incremental improvements to the image fetching logic, starting with the simplest solutions (proper HTTP headers) and progressively adding more sophisticated solutions (rate limiting, browser automation) if needed. We'll also provide a configuration flag to skip image embeddings entirely if they prove too unreliable.

**Current State:**
- `fetch_image()` in `apps/image_utils.py` uses basic `requests.get(url, timeout=timeout)`
- No User-Agent header (appears as bot traffic)
- No Referer header (suspicious behavior)
- No rate limiting (triggers anti-bot protection)
- No fallback mechanism

**Desired State:**
- Progressive enhancement approach:
  1. Add proper HTTP headers (User-Agent, Referer, Accept)
  2. Implement exponential backoff retry logic
  3. Add configurable rate limiting
  4. Optional: Browser automation for difficult sites
  5. Configuration flag to disable image embeddings

## Relevant Files
Use these files to complete the chore:

- `apps/image_utils.py` - Main image fetching utilities; needs HTTP headers, retry logic, and rate limiting
- `apps/image_matcher.py` - CLIP image matcher that calls `fetch_image()` and `extract_embedding()`; needs graceful degradation
- `apps/image_cache.py` - Embedding cache system; already handles cache hits/misses properly
- `apps/database/embedding_generator.py` - Generates embeddings for products; calls `image_matcher` for image embeddings; needs better error handling
- `apps/database/product_ingestion.py` - Ingests products with embeddings; reports image embedding coverage; needs to handle failures gracefully
- `apps/database/database_config.py` - Database configuration; contains `ENABLE_IMAGE_EMBEDDINGS` flag
- `apps/matching_config.py` - Matching configuration; contains `IMAGE_MATCHING_CONFIG` and `IMAGE_EMBEDDINGS` config

### New Files
None required - all changes are modifications to existing files.

## Step by Step Tasks
IMPORTANT: Execute every step in order, top to bottom.

### 1. Add HTTP Headers and User-Agent to Image Fetching
- Modify `fetch_image()` in `apps/image_utils.py` to include proper HTTP headers:
  - `User-Agent`: Realistic browser user agent (e.g., Chrome on macOS)
  - `Referer`: Set to the product URL or retailer homepage
  - `Accept`: Image content types (image/webp, image/jpeg, image/png, etc.)
  - `Accept-Language`: th-TH,en-US (Thai and English)
  - `Accept-Encoding`: gzip, deflate, br
- Add headers parameter to `fetch_image()` signature for custom headers
- Update `CLIPImageMatcher.extract_embedding()` to pass product URL as Referer

### 2. Implement Exponential Backoff Retry Logic
- Add retry mechanism to `fetch_image()` with exponential backoff:
  - Default: 3 retries with delays of 1s, 2s, 4s
  - Configurable via `IMAGE_MATCHING_CONFIG['max_retries']` and `IMAGE_MATCHING_CONFIG['retry_delay']`
  - Only retry on specific errors: 429 (rate limit), 503 (service unavailable), timeout
  - Don't retry on 404 (not found) or 403 (forbidden)
- Add logging for retry attempts to help diagnose issues
- Update configuration in `apps/matching_config.py` to include retry settings

### 3. Add Rate Limiting to Prevent Anti-Bot Triggers
- Create a simple rate limiter class `ImageFetchRateLimiter` in `apps/image_utils.py`:
  - Token bucket algorithm with configurable rate (e.g., 10 requests per second)
  - Per-domain rate limiting (different limits for different retailers)
  - Thread-safe implementation using `threading.Lock()`
- Add rate limiting configuration to `IMAGE_MATCHING_CONFIG` in `apps/matching_config.py`:
  - `rate_limit_enabled`: True/False
  - `max_requests_per_second`: 5 (conservative default)
  - `per_domain_limits`: Dict mapping domains to custom limits
- Integrate rate limiter into `fetch_image()` before making requests
- Add `time.sleep()` between requests to respect rate limits

### 4. Add Configuration Flag to Skip Image Embeddings
- Update `DATABASE_CONFIG` in `apps/database/database_config.py`:
  - Ensure `ENABLE_IMAGE_EMBEDDINGS` flag is properly documented
  - Add `IMAGE_EMBEDDING_FALLBACK_MODE` option: "skip", "cache_only", "best_effort"
- Update `EmbeddingGenerator` in `apps/database/embedding_generator.py`:
  - Check `ENABLE_IMAGE_EMBEDDINGS` flag before initializing CLIP model
  - Log clear message when image embeddings are disabled
  - Return None for image embeddings when disabled (not empty arrays)
- Update `product_ingestion.py` to report image embedding status clearly:
  - Show "Image embeddings: DISABLED" in report when flag is False
  - Show "Image embeddings: ENABLED (X% success)" when enabled

### 5. Improve Error Handling and Logging
- Add detailed error logging throughout the image fetching pipeline:
  - Log HTTP status codes, error messages, and URLs (truncated for privacy)
  - Track success/failure statistics in `CLIPImageMatcher`
  - Add error categorization: timeout, http_error, invalid_image, cache_error
- Update `batch_extract_embeddings()` in `apps/image_matcher.py`:
  - Continue processing even if some images fail
  - Return partial results with None for failed images
  - Log summary statistics: X/Y successful, failure rate by error type
- Update `generate_batch_image_embeddings()` in `apps/database/embedding_generator.py`:
  - Don't fail entire batch if some images fail
  - Report detailed statistics on success/failure rates

### 6. (Optional) Add Browser Automation Fallback
- Create new file `apps/image_utils_browser.py` with Playwright-based fetching:
  - Function `fetch_image_with_browser(url)` using Playwright
  - Only used as fallback when regular fetching fails multiple times
  - Configurable via `IMAGE_MATCHING_CONFIG['use_browser_fallback']`: False by default
  - Add Playwright to `requirements.txt` as optional dependency
- Update `fetch_and_preprocess()` to use browser fallback on repeated failures
- Add clear documentation that browser automation is optional and slow

### 7. Update Configuration Documentation
- Add detailed comments to `IMAGE_MATCHING_CONFIG` in `apps/matching_config.py`:
  - Document each configuration option
  - Provide recommended values for different scenarios
  - Explain trade-offs (speed vs reliability vs cost)
- Document retry logic and rate limiting behavior
- Add usage examples for different deployment scenarios (local dev, production)

### 8. Test and Validate the Changes
- Run `apps/database/product_ingestion.py --dry-run --verbose` to test image fetching
- Verify HTTP headers are being sent correctly (check logs)
- Test rate limiting with aggressive settings (e.g., 1 req/s)
- Test retry logic by temporarily blocking a domain
- Verify graceful degradation when images fail
- Check that cache is still working properly
- Run with `ENABLE_IMAGE_EMBEDDINGS=False` to verify skip mode works

## Validation Commands
Execute these commands to validate the chore is complete:

- `python3 -m py_compile apps/image_utils.py` - Verify syntax of updated image utilities
- `python3 -m py_compile apps/image_matcher.py` - Verify syntax of updated image matcher
- `python3 -m py_compile apps/database/embedding_generator.py` - Verify syntax of embedding generator
- `python3 apps/image_utils.py` - Run unit tests in image_utils.py (if present)
- `python3 apps/image_matcher.py` - Test CLIP image matcher initialization
- `python3 apps/database/product_ingestion.py --dry-run --retailers thaiwatsadu --verbose` - Test ingestion with image fetching (dry run, single retailer)
- `python3 apps/matching_config.py` - Validate configuration settings
- `grep -r "User-Agent" apps/image_utils.py` - Verify User-Agent header is being set
- `grep -r "ENABLE_IMAGE_EMBEDDINGS" apps/database/` - Verify configuration flag usage

## Notes

**Progressive Enhancement Approach:**
This chore follows a progressive enhancement strategy, implementing solutions in order of complexity:
1. **Quick wins (Steps 1-2)**: HTTP headers and retry logic - 90% of issues solved with minimal code
2. **Moderate complexity (Steps 3-5)**: Rate limiting and error handling - prevents future issues
3. **Advanced (Step 6)**: Browser automation - only if simpler solutions fail, adds significant complexity

**Performance Impact:**
- Rate limiting will slow down image fetching (intentional, prevents bans)
- Retry logic adds latency but improves success rate
- Browser automation is 10-50x slower than HTTP requests (only use as fallback)

**Configuration Philosophy:**
- Conservative defaults that work reliably (low rate limits, aggressive retries)
- Easy to tune for specific deployments (production vs development)
- Clear documentation of trade-offs

**Testing Strategy:**
- Test with dry-run mode first to avoid database writes
- Test with single retailer before processing all products
- Monitor logs for error patterns
- Track success rate improvements before/after changes

**Fallback Behavior:**
If image embeddings continue to fail after all improvements:
- Text-only embeddings are already very powerful (384-dim multilingual model)
- Database supports NULL image_embedding fields
- Hybrid matching can work with text-only (adjust weights)
- Set `ENABLE_IMAGE_EMBEDDINGS=False` to skip entirely
