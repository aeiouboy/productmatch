# Chore: Implement Gemini Flash 2.5 via OpenRouter for Product Matching Optimization

## Metadata
adw_id: `978d5668`
prompt: `research to find data using LLM API to increase the efficiency in matching, saving costs, and speed in matching`

## Chore Description
Implement Google's Gemini Flash 2.5 model via OpenRouter API to enhance the existing product matching system. This approach optimizes for cost-effectiveness and speed while improving matching accuracy. Gemini Flash 2.5 offers excellent performance at a significantly lower cost compared to Claude or GPT-4, making it ideal for high-volume product matching tasks. OpenRouter provides unified API access with competitive pricing and automatic failover capabilities. The implementation will integrate Gemini Flash 2.5 into the current fuzzy matching pipeline to improve Thai language understanding, handle product attribute variations, and increase overall matching confidence while maintaining low operational costs.

## Relevant Files

### Existing Files
- `apps/product_matcher.py` - Current fuzzy matching implementation to analyze and compare against
- `apps/matching_config.py` - Configuration with matching weights and thresholds to inform LLM prompt design
- `apps/product_master/thaiwatsadu_products.json` - Source products with Thai language content
- `apps/product_master/homepro_products.json` - Competitor product data for testing
- `apps/product_master/dohome_products.json` - Additional competitor data
- `apps/output/product_matches.json` - Existing matching results as baseline for comparison
- `apps/output/price_comparison_report.json` - Current performance metrics
- `README.md` - Project context and structure

### New Files
- `apps/llm_matcher.py` - Main LLM-based product matching implementation using Gemini Flash 2.5
- `apps/openrouter_client.py` - OpenRouter API client wrapper with error handling and retry logic
- `apps/gemini_prompts.py` - Prompt templates for Gemini Flash 2.5 product matching
- `apps/test_script/gemini_matching_test.py` - Test script to validate Gemini matching accuracy
- `apps/test_script/cost_tracker.py` - Script to track and analyze OpenRouter API costs
- `apps/output/gemini_matches.json` - LLM-enhanced matching results
- `apps/docs/gemini-integration-guide.md` - Implementation guide and best practices

## Step by Step Tasks
IMPORTANT: Execute every step in order, top to bottom.

### 1. Set Up OpenRouter API Integration
- Create `.env` file with OpenRouter API key configuration
- Install required dependencies: `openai` (OpenRouter is OpenAI-compatible), `requests`
- Create `apps/openrouter_client.py` with OpenRouter API client class
- Implement authentication and base request handling
- Add error handling, retry logic with exponential backoff
- Implement rate limiting to stay within OpenRouter limits
- Add request/response logging for debugging and cost tracking

### 2. Design Gemini Flash 2.5 Prompt Templates
- Create `apps/gemini_prompts.py` with prompt engineering templates
- Design product comparison prompt that includes:
  - Clear instructions for Thai language product matching
  - Product attributes to compare (name, brand, model, description, dimensions, etc.)
  - Weighted scoring criteria matching existing config
  - Output format specification (JSON with confidence score and reasoning)
- Create prompt for product attribute extraction/normalization
- Design system prompt optimized for Gemini Flash 2.5 capabilities
- Include few-shot examples for better matching accuracy
- Test prompt variations to optimize token usage

### 3. Implement Core LLM Matching Logic
- Create `apps/llm_matcher.py` with main matching implementation
- Build function to prepare product data for LLM input (format, clean, structure)
- Implement batch comparison logic to reduce API calls:
  - Group candidate products into single prompt when possible
  - Use fuzzy matching pre-filter to reduce candidates from thousands to top 10-20
- Create matching function that calls OpenRouter with Gemini Flash 2.5
- Parse LLM JSON responses and extract confidence scores
- Implement fallback to fuzzy matching if API fails
- Add result caching to avoid redundant API calls for same product pairs

### 4. Build Hybrid Matching Pipeline
- Integrate LLM matcher into existing matching workflow
- Implement two-stage matching approach:
  - Stage 1: Fuzzy matching to filter top N candidates (fast, free)
  - Stage 2: Gemini Flash 2.5 for final scoring of filtered candidates (accurate, low cost)
- Add configuration to toggle between matching modes (fuzzy-only, LLM-only, hybrid)
- Implement confidence threshold logic (use fuzzy score if already high, LLM for uncertain cases)
- Create batch processing workflow for large product catalogs
- Add progress tracking and ETA estimation for long-running matches

### 5. Implement Cost Tracking and Monitoring
- Create `apps/test_script/cost_tracker.py` for API usage monitoring
- Track token usage per request (input and output tokens)
- Calculate cost per request using OpenRouter pricing for Gemini Flash 2.5
- Aggregate total costs by matching session
- Create cost summary report showing:
  - Total API calls made
  - Total tokens consumed
  - Total cost in USD
  - Average cost per product match
  - Cost comparison vs fuzzy matching baseline
- Add warnings when approaching cost budgets

### 6. Build Testing and Validation Suite
- Create `apps/test_script/gemini_matching_test.py` for validation
- Test on sample dataset (50-100 products from different categories)
- Compare Gemini results against fuzzy matching baseline
- Measure matching accuracy metrics:
  - True positives (correctly matched products)
  - False positives (incorrectly matched products)
  - False negatives (missed matches)
  - Precision, recall, F1 score
- Test edge cases: Thai language variations, similar products, missing data
- Validate JSON response parsing and error handling
- Test API failure scenarios and fallback behavior

### 7. Optimize Performance and Costs
- Implement smart caching strategy:
  - Cache LLM responses by product pair hash
  - Store embeddings if using embedding-based pre-filtering
  - Invalidate cache when product data updates
- Optimize prompt to reduce token usage without sacrificing accuracy
- Fine-tune fuzzy matching pre-filter threshold to balance speed and accuracy
- Implement request batching to reduce API overhead
- Add option for parallel API calls (respecting rate limits)
- Profile performance bottlenecks and optimize

### 8. Create Configuration and CLI Interface
- Add Gemini/OpenRouter configuration to `apps/matching_config.py`:
  - API endpoint and model selection
  - Confidence thresholds for hybrid matching
  - Cache settings
  - Cost budget limits
  - Retry and timeout settings
- Update CLI interface to support LLM matching options:
  - `--use-llm` flag to enable LLM matching
  - `--matching-mode` to select fuzzy/llm/hybrid
  - `--llm-model` to specify Gemini model version
  - `--max-cost` to set cost budget limit
  - `--cache-dir` to specify cache location
- Add verbose output showing API calls, costs, and performance

### 9. Generate Enhanced Matching Results
- Run full matching process using Gemini Flash 2.5 hybrid approach
- Generate `apps/output/gemini_matches.json` with LLM-enhanced results
- Include in output:
  - All standard matching fields
  - LLM confidence scores and reasoning
  - Whether match was LLM-scored or fuzzy-only
  - API cost attribution per match
- Create comparison report showing improvement over baseline
- Generate cost analysis report for the matching run
- Document matching accuracy improvements

### 10. Write Implementation Guide and Documentation
- Create `apps/docs/gemini-integration-guide.md` with:
  - Overview of Gemini Flash 2.5 integration approach
  - Setup instructions (API key, dependencies, configuration)
  - Usage examples and common workflows
  - Prompt engineering best practices
  - Cost optimization strategies
  - Troubleshooting guide
  - Performance tuning recommendations
- Add inline documentation to all new Python modules
- Document API rate limits and cost structure
- Include examples of API requests and responses

### 11. Validate Complete Implementation
- Run end-to-end test on full product catalog
- Verify all output files are generated correctly
- Check cost tracking accuracy against OpenRouter dashboard
- Validate matching results quality (spot-check sample matches)
- Test error handling and fallback mechanisms
- Ensure caching works correctly
- Verify documentation is complete and accurate
- Confirm code follows project conventions and is maintainable

## Validation Commands
Execute these commands to validate the chore is complete:

- `python3 -m py_compile apps/openrouter_client.py` - Verify OpenRouter client compiles
- `python3 -m py_compile apps/llm_matcher.py` - Verify LLM matcher compiles
- `python3 -m py_compile apps/gemini_prompts.py` - Verify prompt templates compile
- `python3 -m py_compile apps/test_script/gemini_matching_test.py` - Verify test script compiles
- `python3 -m py_compile apps/test_script/cost_tracker.py` - Verify cost tracker compiles
- `test -f .env && grep -q "OPENROUTER_API_KEY" .env && echo "OpenRouter API key configured"` - Verify API key setup
- `python3 apps/llm_matcher.py --help` - Test CLI interface
- `python3 apps/test_script/gemini_matching_test.py` - Run validation tests on sample data
- `ls -la apps/output/gemini_matches.json` - Verify LLM matching results exist
- `ls -la apps/docs/gemini-integration-guide.md` - Verify documentation exists
- `python3 apps/test_script/cost_tracker.py` - Generate cost analysis report
- `grep -i "gemini" apps/matching_config.py | wc -l` - Verify Gemini configuration added

## Notes

### Why Gemini Flash 2.5 via OpenRouter?

**Cost Efficiency:**
- Gemini Flash 2.5 via OpenRouter: ~$0.075 per 1M input tokens, ~$0.30 per 1M output tokens
- This is 40x cheaper than GPT-4 and 40x cheaper than Claude 3 Sonnet
- For 10,000 product comparisons (~500 tokens each), estimated cost: $0.40-$2.00
- Current fuzzy matching is free, but LLM provides significant accuracy improvements

**Performance:**
- Gemini Flash 2.5 is optimized for speed with competitive accuracy
- Low latency responses (typically 1-3 seconds per request)
- Supports high throughput for batch processing
- Good balance of speed, cost, and quality for product matching use case

**OpenRouter Benefits:**
- Unified API interface (OpenAI-compatible)
- Automatic failover to alternative models if primary is unavailable
- Competitive pricing and transparent cost tracking
- No need for separate Google Cloud/Vertex AI setup
- Easy to switch models without code changes

### Thai Language Support
- Gemini models have excellent Thai language support (Google's multilingual training)
- Better Thai language understanding than most Western-focused models
- Can handle mixed Thai-English product names and descriptions
- Understands Thai retail terminology and product categories

### Hybrid Matching Strategy
- **Stage 1 (Fuzzy):** Filter 5,000+ competitor products down to top 20 candidates per Thai Watsadu product
- **Stage 2 (Gemini):** LLM scoring on only the 20 filtered candidates for final ranking
- This reduces API calls by 99%+ while maintaining high accuracy
- Only use LLM when fuzzy confidence is between 40-80% (uncertain matches)
- High-confidence fuzzy matches (>80%) don't need expensive LLM verification

### Data Volume and Cost Projections
- Thai Watsadu catalog: ~5,000-10,000 products (estimated from sample)
- Competitor products: ~20,000-30,000 total across 5 retailers
- With hybrid approach: ~2-5 LLM calls per Thai Watsadu product on average
- Total LLM calls: 10,000-50,000 per full matching run
- Estimated cost per full run: $2-$10 (extremely affordable)
- With caching, repeat runs cost almost nothing

### Performance Optimization
- **Caching:** Cache LLM responses by product pair hash to avoid redundant calls
- **Pre-filtering:** Use fuzzy matching to reduce candidate pool by 99%+
- **Batching:** Include multiple product comparisons in single API call when possible
- **Parallel Processing:** Run multiple API calls concurrently (respect rate limits)
- **Smart Thresholds:** Only use LLM for uncertain matches (40-80% fuzzy confidence)
- **Progressive Enhancement:** Start with fuzzy-only, add LLM for specific categories/scenarios

### Success Metrics
- **Matching Accuracy:** Target 15-25% improvement in precision/recall vs fuzzy-only
- **Cost Efficiency:** Target <$0.001 per product match (very achievable with Gemini)
- **Processing Speed:** Target <10 seconds per product including LLM calls
- **ROI:** Better price discovery should save >>$10 in purchasing decisions
- **Thai Language:** Improved handling of Thai language product variations

### Risk Mitigation
- **API Downtime:** Automatic fallback to fuzzy matching if OpenRouter unavailable
- **Cost Overruns:** Hard limits on API budget with warnings at 50%, 75%, 90%
- **Rate Limiting:** Exponential backoff and request queuing with retry logic
- **Accuracy Regression:** A/B test on sample data before full deployment
- **Model Changes:** Abstract model selection in config for easy switching

### Implementation Priorities
1. **High Priority:** OpenRouter client, basic LLM matching, hybrid pipeline
2. **Medium Priority:** Cost tracking, caching, error handling
3. **Nice to Have:** Advanced prompt optimization, parallel processing, detailed analytics
