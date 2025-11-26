"""
Product Matching Configuration Module

This module defines configurable weights and thresholds for the product matching algorithm.
The weights determine how much each product attribute contributes to the overall match score.
"""

# Matching weight percentages for each field (must sum to 100%)
# OPTIMIZED: Increased brand/model weights to reduce false positives
# Decreased description weight as it causes too many incorrect matches
MATCHING_WEIGHTS = {
    'product_name': 25,      # Product name similarity (reduced from 30)
    'brand': 20,             # Brand matching (INCREASED from 15 - critical for accuracy)
    'model': 20,             # Model number/code matching (INCREASED from 15 - critical for accuracy)
    'category': 8,           # Product category similarity (reduced from 10)
    'description': 5,        # Description text similarity (REDUCED from 10 - causes false matches)
    'dimensions': 12,        # Physical dimensions matching (INCREASED from 10)
    'material': 5,           # Material composition
    'color': 5,              # Color matching
}

# Validate that weights sum to 100%
assert sum(MATCHING_WEIGHTS.values()) == 100, "Matching weights must sum to 100%"

# Minimum confidence threshold for considering a match (0-100%)
# OPTIMIZED: Lowered from 60.0 to 50.0 to improve recall (find more matches)
# With stricter brand/model matching, this won't significantly hurt precision
MINIMUM_CONFIDENCE_THRESHOLD = 50.0

# Fuzzy matching configuration
# OPTIMIZED: Adjusted thresholds to reduce false positives while maintaining recall
FUZZY_MATCHING = {
    'algorithm': 'token_sort_ratio',  # Algorithm type: token_sort_ratio, ratio, partial_ratio
    'min_name_similarity': 60,        # Minimum similarity for product names (LOWERED from 70 for recall)
    'min_brand_similarity': 85,       # Minimum similarity for brand names (INCREASED from 80)
    'min_model_similarity': 80,       # Minimum similarity for model numbers (DECREASED from 85 - too strict)
    'min_category_similarity': 50,    # Minimum similarity for categories (LOWERED from 60)
    'min_description_similarity': 40, # Minimum similarity for descriptions (LOWERED from 50)
}

# Field normalization settings
NORMALIZATION = {
    'case_sensitive': False,          # Convert all text to lowercase for comparison
    'remove_special_chars': True,     # Remove special characters from text
    'normalize_whitespace': True,     # Normalize multiple spaces to single space
    'trim_whitespace': True,          # Remove leading/trailing whitespace
}

# Advanced Text Normalization Configuration
# Enables comprehensive normalization via text_normalizer.py to improve matching accuracy from 60-75% to 90%+ recall
# This addresses: promotional text (1แถม1, BUY1GET1), unit variations (มม vs mm), model number formatting,
# descriptive text variations, and color/finish descriptors
NORMALIZATION_CONFIG = {
    # Master switches
    'use_advanced_normalization': True,   # Enable advanced normalization pipeline (set False for baseline)
    'normalization_mode': 'fuzzy',        # Mode: 'fuzzy' (aggressive), 'extract' (preserve structure), 'minimal' (units only)

    # Feature toggles
    'normalize_thai_chars': True,         # Normalize Thai character variations (ล๊อค → ล็อก, Unicode NFC)
    'remove_promotional_text': True,      # Strip promotional keywords (1แถม1, BUY1GET1, โปรโมชั่น, ของแท้, ส่งไว, ฟรี, etc.)
    'normalize_model_numbers': True,      # Standardize model formatting (877 CP 40MM → 877CP40MM, 877- → 877)
    'normalize_units': True,              # Normalize Thai/English units (มม → mm, นิ้ว → inch, 5 กก. → 5kg)
    'remove_colors': 'non_critical',      # Color removal: 'none' (keep all), 'non_critical' (remove finishes like สีโครม), 'all' (remove all)
    'standardize_formatting': True,       # Normalize whitespace, punctuation, parentheses

    # Matching enhancements
    'use_token_matching': True,           # Enable token-based matching for word reordering
    'use_model_extraction': True,         # Extract and compare model numbers separately
    'use_dimension_matching': True,       # Dimension-aware matching (40mm strongly matches 40 มม)
    'use_brand_normalization': True,      # Normalize brand names (NIPPON PAINT → NIPPON)

    # Bonus scoring for exact matches (added to overall score)
    'model_match_bonus': 15,              # Bonus points for exact model number match
    'dimension_match_bonus': 10,          # Bonus points for exact dimension match
    'brand_match_bonus': 5,               # Bonus points for normalized brand match
}

# Dimension matching settings
# OPTIMIZED: Reduced tolerance to be stricter on dimension matching
DIMENSION_MATCHING = {
    'tolerance_percent': 3,           # Allow 3% tolerance (REDUCED from 5% to reduce false positives)
    'parse_units': True,              # Try to parse and normalize units (cm, mm, inch, etc.)
    'extract_numbers': True,          # Extract numeric values from dimension strings
}

# Price comparison settings
PRICE_COMPARISON = {
    'use_current_price': True,        # Use current_price (after discount) for comparison
    'use_original_price': False,      # Use original_price instead of current_price
    'currency': 'THB',                # Currency for price display
}

# Output settings
OUTPUT_CONFIG = {
    'max_matches_per_product': 5,     # Maximum number of matches to return per product
    'include_low_confidence': False,  # Include matches below threshold in output (for debugging)
    'sort_by_confidence': True,       # Sort matches by confidence score (highest first)
    'include_score_breakdown': True,  # Include individual field scores in output
}

# Retailer configuration
RETAILERS = [
    'HomePro',
    'DoHome',
    'Boonthavorn',
    'GlobalHouse',
    'MegaHome',
]

# File paths configuration
FILE_PATHS = {
    'thaiwatsadu': 'apps/product_master/thaiwatsadu_products.json',
    'homepro': 'apps/product_master/homepro_products.json',
    'dohome': 'apps/product_master/dohome_products.json',
    'boonthavorn': 'apps/product_master/boonthavorn_products.json',
    'globalhouse': 'apps/product_master/globalhouse_products.json',
    'megahome': 'apps/product_master/megahome_products.json',
}

# Output file paths
OUTPUT_PATHS = {
    'matches': 'apps/output/product_matches.json',
    'price_comparison': 'apps/output/price_comparison_report.json',
    'summary': 'apps/output/price_comparison_summary.txt',
    'state_dir': 'apps/output/.matching_state/',
}

# Performance settings
# PARALLEL PROCESSING CONFIGURATION:
# - Enables concurrent processing across multiple CPU cores for significant performance improvement
# - Expected speedup: 3-4x faster on multi-core systems with 4+ workers
# - When to ENABLE (True): Production runs, large datasets, performance-critical scenarios
# - When to DISABLE (False): Debugging, troubleshooting, single-core systems, memory-constrained environments
PERFORMANCE = {
    'enable_caching': True,           # Cache fuzzy matching results for repeated comparisons
    'batch_size': 100,                # Process products in batches for progress reporting
    'parallel_processing': True,      # Enable multiprocessing for faster processing (set to False for debugging)
    'max_workers': 4,                 # Maximum number of worker processes (typically set to CPU core count)
}

# Logging configuration
LOGGING = {
    'level': 'INFO',                  # Logging level: DEBUG, INFO, WARNING, ERROR
    'show_progress': True,            # Show progress bar during matching
    'log_file': None,                 # Optional log file path (None for console only)
}

# LLM / Gemini Configuration (via OpenRouter)
# This enables LLM-enhanced product matching using Google's Gemini 2.5 Flash Lite
LLM_CONFIG = {
    'enabled': True,                  # Enable LLM-enhanced matching
    'model': 'google/gemini-2.5-flash-lite',  # Gemini model via OpenRouter
    'api_provider': 'openrouter',     # API provider (openrouter)
    'api_key_env': 'OPENROUTER_API_KEY',    # Environment variable for API key

    # Matching strategy
    'matching_mode': 'hybrid',        # Mode: 'fuzzy' (no LLM), 'llm' (LLM only), 'hybrid' (fuzzy + LLM)
    'fuzzy_prefilter_count': 20,     # Number of candidates to pass to LLM after fuzzy filtering
    'use_llm_threshold': (40.0, 80.0),  # (min, max) fuzzy confidence range where LLM is used

    # Cost and performance
    'enable_cache': True,             # Cache LLM responses to avoid redundant API calls
    'cache_dir': 'apps/.cache/llm_responses',  # Directory for LLM response cache
    'max_cost_per_run': 10.0,         # Maximum allowed cost per matching run (USD)
    'api_timeout': 30,                # API request timeout in seconds
    'max_retries': 3,                 # Maximum retry attempts for failed API requests

    # Prompt configuration
    'temperature': 0.3,               # LLM temperature (0.0-1.0, lower = more consistent)
    'max_tokens': 10000,               # Maximum tokens per response (increased to prevent truncation)
    'include_field_scores': True,     # Include detailed field-by-field scores in LLM output

    # Token limits documentation:
    # - 2000 tokens: Minimum for basic matching (may truncate with many candidates)
    # - 3000 tokens: Recommended for product matching (handles 10-20 candidates safely)
    # - 4000+ tokens: For complex matching with detailed reasoning
    # Note: Higher limits increase cost but prevent JSON truncation errors

    # Output paths
    'output_paths': {
        'gemini_matches': 'apps/output/gemini_matches.json',
        'usage_log': 'apps/output/llm_usage_log.json',
        'cost_report': 'apps/output/llm_cost_report.txt',
    }
}

# State Management Configuration
# Enables checkpoint/resume functionality for product matching
STATE_CONFIG = {
    'enabled': True,                  # Enable state checkpointing and resume functionality
    'checkpoint_interval': 100,       # Save checkpoint every N products processed
    'state_dir': 'apps/output/.matching_state/',  # Directory to store state files
    'auto_resume': 'prompt',          # Resume behavior: 'prompt' (ask user), 'always', 'never'
    'keep_old_states': False,         # Keep old state files after successful completion
}

# Retailer-Specific Configuration Overrides
# Evidence-based configurations to address retailer-specific naming patterns and performance variance
# Research shows F1 scores vary from 5.30% (GlobalHouse) to 32.98% (Boonthavorn)
# Each retailer has different naming conventions, name lengths, and data quality
RETAILER_SPECIFIC_CONFIG = {
    'HomePro': {
        'rationale': (
            'HomePro has 1,741 false positives from same brand/model but different specs. '
            'Evidence: Base A vs B products, 15-year vs 10-year grade paints matched incorrectly. '
            'Strategy: Increase thresholds and model weight to be more strict and reduce false positives.'
        ),
        'fuzzy_matching': {
            'min_brand_similarity': 90,      # INCREASED from 85 (stricter brand matching)
            'min_model_similarity': 85,      # INCREASED from 80 (distinguish product variants)
            'min_name_similarity': 65,       # INCREASED from 60 (higher quality threshold)
            'min_category_similarity': 50,   # Keep same as global
            'min_description_similarity': 40, # Keep same as global
        },
        'weights': {
            'model': 30,                     # INCREASED from 20 (critical for distinguishing variants)
            'brand': 20,                     # Keep same
            'product_name': 20,              # DECREASED from 25 (less reliable for HomePro)
            'dimensions': 10,                # DECREASED from 12 (less distinctive)
            'description': 10,               # INCREASED from 5 (detailed descriptions available)
            'category': 5,                   # Keep same
            'material': 2.5,                 # Keep same
            'color': 2.5,                    # Keep same
        },
        'expected_improvement': 'F1: 32.65% → 42-45% (+30-38%)',
    },
    'GlobalHouse': {
        'rationale': (
            'GlobalHouse has 97.1% false negative rate (1,750 missed matches!). '
            'Evidence: Longest avg name (57.8 chars), different naming structure. '
            'Strategy: Dramatically lower thresholds and increase name/model weights to improve recall.'
        ),
        'fuzzy_matching': {
            'min_brand_similarity': 80,      # DECREASED from 85 (too strict, missing matches)
            'min_model_similarity': 75,      # DECREASED from 80 (too strict)
            'min_name_similarity': 55,       # DECREASED from 60 (significantly looser)
            'min_category_similarity': 45,   # DECREASED from 50 (looser)
            'min_description_similarity': 35, # DECREASED from 40 (much looser)
        },
        'weights': {
            'product_name': 35,              # INCREASED from 25 (different naming structure, most reliable)
            'model': 25,                     # INCREASED from 20 (important identifier)
            'brand': 15,                     # DECREASED from 20 (less reliable for GlobalHouse)
            'category': 10,                  # INCREASED from 8 (use category more)
            'description': 8,                # INCREASED from 5 (long descriptions available)
            'dimensions': 7,                 # DECREASED from 12 (less standardized)
            'material': 0,                   # DECREASED from 5 (not reliable)
            'color': 0,                      # DECREASED from 5 (not reliable)
        },
        'expected_improvement': 'F1: 5.30% → 20%+ (+277%)',
    },
    'DoHome': {
        'rationale': (
            'DoHome has 807 false positives, similar patterns to HomePro. '
            'Evidence: 81.4% brand prefix in name, same brand/model different sizes matched. '
            'Strategy: Increase model weight and thresholds to reduce false positives.'
        ),
        'fuzzy_matching': {
            'min_brand_similarity': 85,      # Keep same as global
            'min_model_similarity': 85,      # INCREASED from 80 (distinguish variants)
            'min_name_similarity': 65,       # INCREASED from 60 (stricter)
            'min_category_similarity': 50,   # Keep same
            'min_description_similarity': 40, # Keep same
        },
        'weights': {
            'model': 30,                     # INCREASED from 20 (critical for size variants)
            'brand': 20,                     # Keep same
            'product_name': 20,              # DECREASED from 25 (brand already in name)
            'dimensions': 10,                # DECREASED from 12
            'description': 10,               # INCREASED from 5 (good descriptions)
            'category': 5,                   # Keep same
            'material': 2.5,                 # Keep same
            'color': 2.5,                    # Keep same
        },
        'expected_improvement': 'F1: 28.98% → 38-40% (+31-38%)',
    },
    # Boonthavorn and MegaHome use global defaults (already performing reasonably well)
}

# Validate retailer-specific weights sum to 100%
for retailer, config in RETAILER_SPECIFIC_CONFIG.items():
    if 'weights' in config:
        total = sum(config['weights'].values())
        assert total == 100, f"{retailer} weights sum to {total}, must be 100"


def get_retailer_config(retailer_name, config_type='all'):
    """
    Get retailer-specific configuration, falling back to global config if not defined.

    Args:
        retailer_name (str): Name of the retailer (e.g., 'HomePro', 'GlobalHouse')
        config_type (str): Type of config to retrieve:
            - 'all': Return complete config (fuzzy_matching + weights)
            - 'fuzzy_matching': Return only fuzzy matching thresholds
            - 'weights': Return only matching weights
            - 'rationale': Return configuration rationale

    Returns:
        dict: Retailer-specific configuration or global defaults

    Examples:
        >>> config = get_retailer_config('HomePro', 'fuzzy_matching')
        >>> # Returns HomePro-specific fuzzy matching thresholds

        >>> weights = get_retailer_config('GlobalHouse', 'weights')
        >>> # Returns GlobalHouse-specific matching weights

        >>> config = get_retailer_config('UnknownRetailer', 'all')
        >>> # Returns global defaults (FUZZY_MATCHING + MATCHING_WEIGHTS)
    """
    retailer_config = RETAILER_SPECIFIC_CONFIG.get(retailer_name)

    # If no retailer-specific config, return global defaults
    if not retailer_config:
        if config_type == 'fuzzy_matching':
            return FUZZY_MATCHING
        elif config_type == 'weights':
            return MATCHING_WEIGHTS
        elif config_type == 'rationale':
            return 'Using global configuration (no retailer-specific overrides defined)'
        else:  # 'all'
            return {
                'fuzzy_matching': FUZZY_MATCHING,
                'weights': MATCHING_WEIGHTS,
                'rationale': 'Global defaults'
            }

    # Return requested config type
    if config_type == 'fuzzy_matching':
        return retailer_config.get('fuzzy_matching', FUZZY_MATCHING)
    elif config_type == 'weights':
        return retailer_config.get('weights', MATCHING_WEIGHTS)
    elif config_type == 'rationale':
        return retailer_config.get('rationale', 'No rationale provided')
    else:  # 'all'
        return retailer_config


def get_weight(field_name):
    """
    Get the matching weight for a specific field.

    Args:
        field_name (str): Name of the field (e.g., 'product_name', 'brand')

    Returns:
        int: Weight percentage for the field (0-100)
    """
    return MATCHING_WEIGHTS.get(field_name, 0)


def get_weight_for_retailer(field_name, retailer_name=None):
    """
    Get the matching weight for a specific field, with optional retailer override.

    Args:
        field_name (str): Name of the field
        retailer_name (str, optional): Retailer name for retailer-specific weights

    Returns:
        int: Weight percentage for the field (0-100)
    """
    if retailer_name:
        weights = get_retailer_config(retailer_name, 'weights')
        return weights.get(field_name, 0)
    return MATCHING_WEIGHTS.get(field_name, 0)


def get_fuzzy_threshold(field_name, retailer_name=None):
    """
    Get the minimum fuzzy matching similarity threshold for a specific field.
    With optional retailer-specific override.

    Args:
        field_name (str): Name of the field (e.g., 'name', 'brand', 'model')
        retailer_name (str, optional): Retailer name for retailer-specific thresholds

    Returns:
        int: Minimum similarity threshold (0-100)
    """
    if retailer_name:
        fuzzy_config = get_retailer_config(retailer_name, 'fuzzy_matching')
    else:
        fuzzy_config = FUZZY_MATCHING

    key = f'min_{field_name}_similarity'
    return fuzzy_config.get(key, 50)


# Image Matching Configuration (Phase 2)
# Enables CLIP-based visual similarity matching to improve accuracy
# Uses hybrid scoring: combines text similarity with image similarity
#
# ANTI-BOT PROTECTION:
# - Proper HTTP headers (User-Agent, Referer, Accept) mimic real browsers
# - Exponential backoff retry logic handles transient failures
# - Rate limiting prevents triggering anti-bot detection
# - Conservative defaults prioritize reliability over speed
#
# PERFORMANCE TUNING:
# - Local development: rate_limit_enabled=False, max_retries=1 (faster)
# - Production: rate_limit_enabled=True, max_retries=3 (reliable)
# - High-traffic sites: Lower per_domain_limits (e.g., 2.0 req/s)
#
# FALLBACK BEHAVIOR:
# - Set DATABASE_CONFIG.ENABLE_IMAGE_EMBEDDINGS=False to disable completely
# - Set IMAGE_EMBEDDING_FALLBACK_MODE='skip' to fail fast on errors
# - Set IMAGE_EMBEDDING_FALLBACK_MODE='cache_only' to avoid network requests
# - Default 'best_effort' mode continues processing despite failures
IMAGE_MATCHING_CONFIG = {
    # Model and caching settings
    'enabled': True,                      # Enable image-based matching validation
    'model_name': 'openai/clip-vit-base-patch32',  # CLIP model (512-dim embeddings)
    'cache_dir': 'apps/.cache/image_embeddings',  # Cache directory for embeddings
    'batch_size': 32,                     # Batch size for GPU processing
    'device': 'cpu',                      # Device: 'cuda' for GPU, 'cpu' for CPU
    'cache_ttl': 2592000,                 # Cache time-to-live: 30 days in seconds

    # Image fetching settings
    'timeout': 10,                        # Timeout in seconds for image fetch (per attempt)

    # Retry logic configuration (exponential backoff)
    # Examples: attempt 1 (1s), attempt 2 (2s), attempt 3 (4s)
    'max_retries': 3,                     # Maximum retry attempts for failed image fetches
    'retry_delay': 1.0,                   # Initial delay between retries in seconds (doubles each retry)
    # NOTE: Retries are smart - don't retry 404 errors, but can optionally retry 403 with longer delays

    # 403 Forbidden retry configuration (for anti-bot triggered errors)
    # IMPORTANT: Retry 403 errors with longer delays to avoid triggering bans
    # Strategy: Use very long delays (5s, 10s, 20s) and fewer retries than other errors
    'retry_403_errors': True,             # Enable retrying 403 Forbidden errors (default: True)
    'retry_403_delay': 5.0,               # Initial delay for 403 retries in seconds (longer than normal retries)
    'max_403_retries': 2,                 # Maximum retry attempts for 403 errors (fewer than max_retries)

    # Rate limiting configuration (prevents anti-bot triggers)
    # IMPORTANT: Adjust based on your deployment scenario
    # TUNED: Further reduced from 2.0 to 1.0 req/s to minimize 403 errors
    # Evidence: 403 errors indicate anti-bot detection is being triggered
    # Conservative approach prioritizes reliability over speed
    'rate_limit_enabled': True,           # Enable rate limiting for image fetches
    'max_requests_per_second': 1.0,       # Global rate limit (1 req/s = 1 image every 1000ms) - REDUCED from 2.0
    'per_domain_limits': {                # Per-domain custom rate limits (required for problematic retailers)
        # HomePro: Conservative rate limit (name standardization issues, needs caution)
        'www.homepro.co.th': 1.0,        # REDUCED from 1.5
        'cdn.homepro.co.th': 1.0,        # REDUCED from 1.5

        # DoHome: Conservative rate limit (similar patterns to HomePro)
        'www.dohome.co.th': 1.0,         # REDUCED from 1.5
        'cdn.dohome.co.th': 1.0,         # REDUCED from 1.5

        # BoonThavorn: Moderate limit (better performance observed)
        'www.boonthavorn.com': 1.5,      # REDUCED from 2.0
        'cdn.boonthavorn.com': 1.5,      # REDUCED from 2.0

        # GlobalHouse: STRICTEST limit (97.1% false negative rate, most problematic)
        'www.globalhouse.co.th': 0.5,    # REDUCED from 1.0 (most aggressive anti-bot)
        'cdn.globalhouse.co.th': 0.5,    # REDUCED from 1.0 (most aggressive anti-bot)

        # MegaHome: Moderate limit
        'www.megahome.co.th': 1.5,       # REDUCED from 2.0
        'cdn.megahome.co.th': 1.5,       # REDUCED from 2.0

        # ThaiWatsadu: Reduced limit (main source of 403 errors)
        'www.thaiwatsadu.com': 1.0,      # REDUCED from 3.0 (high 403 rate observed)
        'cdn.thaiwatsadu.com': 1.0,      # REDUCED from 3.0
    },
    # RATE LIMIT EXAMPLES:
    # - 1.0 req/s = Very conservative, slowest, safest (1000ms between requests)
    # - 2.0 req/s = Conservative, good for most retailers (500ms between requests) [DEFAULT]
    # - 5.0 req/s = Moderate, for lenient sites or CDNs (200ms between requests)
    # - 10.0 req/s = Aggressive, only for CDNs (100ms between requests)
    # - 0 or disabled = No rate limiting, fastest but risky (may trigger bans)
    #
    # CONFIGURATION SCENARIOS:
    # Development/Testing: Set rate_limit_enabled=False or max_requests_per_second=10.0 for faster iteration
    # Production: Use current conservative settings (2.0 global, 1.0-3.0 per-domain)
    # High 403 Errors: Further reduce rate limits (e.g., 1.0 global, 0.5 for problematic domains)
    # Emergency: Set IMAGE_EMBEDDING_FALLBACK_MODE='cache_only' in database_config.py

    # Matching thresholds
    'min_image_score': 60,                # Minimum image similarity score to consider a match
    'uncertainty_range': (50, 80),        # Confidence range where image validation is applied

    # Hybrid scoring weights
    'hybrid_weights': {
        'text_weight': 0.6,               # Weight for text-based score (fuzzy + LLM)
        'image_weight': 0.4,              # Weight for image similarity score
    },
}


def get_image_config():
    """
    Get image matching configuration.

    Returns:
        dict: Image matching configuration settings
    """
    return IMAGE_MATCHING_CONFIG.copy()


# Multi-modal Matching Configuration (Text + Image Embeddings)
# Combines text embeddings (sentence transformers) with image embeddings (CLIP)
# Stored in Supabase pgvector for efficient semantic search
MULTIMODAL_MATCHING = {
    'enabled': False,                     # Enable multi-modal matching (requires image embeddings in database)
    'text_embedding_weight': 0.5,         # Weight for text embedding similarity (0-1)
    'image_embedding_weight': 0.5,        # Weight for image embedding similarity (0-1)
    'require_image': False,               # Require both products to have images (strict mode)
    'fallback_to_text': True,             # Fall back to text-only if image missing
    'min_multimodal_score': 0.7,          # Minimum combined similarity score (0-1)
}

# Image embedding configuration for vector database
IMAGE_EMBEDDINGS = {
    'enabled': True,                              # Enable image-based features
    'clip_model': 'openai/clip-vit-base-patch32', # CLIP model for embeddings
    'embedding_dimension': 512,                   # CLIP embedding size
    'cache_embeddings': True,                     # Cache image embeddings locally
    'batch_size': 16,                             # Batch size for image processing
}

# Attribute Matching Configuration
# Enables structured attribute extraction and normalization for improved matching
# Extracts: color, size, dimensions, voltage, material, capacity, model number
ATTRIBUTE_MATCHING_CONFIG = {
    'enabled': True,                          # Enable attribute-based matching
    'use_category_weights': True,             # Use category-specific attribute weights
    'default_weight': 0.2,                    # Default attribute weight in hybrid scoring (20%)

    # Attribute extraction patterns (see attribute_extractor.py for details)
    # These are imported from attribute_extractor.py, documented here for reference
    'extracted_attributes': [
        'voltage',      # Voltage specifications (e.g., 220V, 110-240V)
        'power',        # Power ratings (e.g., 500W, 1.5HP)
        'dimensions',   # Physical dimensions (e.g., 10x20x30 cm)
        'capacity',     # Volume capacity (e.g., 5L, 500ml)
        'model',        # Model numbers (e.g., ABC-123)
        'color',        # Color attributes
        'material',     # Material composition
        'size',         # Size classifications (S, M, L, etc.)
    ],

    # Minimum attribute similarity thresholds
    'min_attribute_score': 50,                # Minimum overall attribute score (0-100)
    'strict_mode': False,                     # Require exact matches for critical attributes

    # Category-specific attribute importance (imported from attribute_extractor.py)
    # Defines which attributes matter most for each product category
    'category_weights': {
        'electronics': ['voltage', 'power', 'model', 'dimensions'],
        'construction': ['dimensions', 'material', 'capacity'],
        'tools': ['dimensions', 'material', 'power', 'voltage'],
        'furniture': ['dimensions', 'material', 'color', 'size'],
    },
}


def get_multimodal_config():
    """
    Get multi-modal matching configuration.

    Returns:
        dict: Multi-modal matching configuration settings
    """
    return MULTIMODAL_MATCHING.copy()


def get_image_embedding_config():
    """
    Get image embedding configuration for vector database.

    Returns:
        dict: Image embedding configuration settings
    """
    return IMAGE_EMBEDDINGS.copy()


def get_attribute_config():
    """
    Get attribute matching configuration.

    Returns:
        dict: Attribute matching configuration settings
    """
    return ATTRIBUTE_MATCHING_CONFIG.copy()


# Specification Matching Configuration
# Enables specification-aware matching to prevent matching products with same brand/model
# but different critical specifications (size, dimensions, voltage, class/grade)
#
# Examples of prevented false positives:
# - STANLEY 40mm wrench vs STANLEY 50mm wrench
# - SCG Class 5 pipe vs SCG Class 13.5 pipe
# - ISON 40MM lock vs ISON 50MM lock
# - Paint 5L vs Paint 17.5L
#
# Design: Uses specification_matcher.py for exact comparison (not fuzzy normalization)
# to preserve discriminative information needed to distinguish different specifications
SPECIFICATION_MATCHING_CONFIG = {
    'enabled': True,                      # Enable specification matching validation

    # Categories requiring EXACT specification match (0% tolerance)
    # These products have critical size/spec differences that should prevent matching
    'strict_categories': [
        'tools',
        'hand_tools',
        'power_tools',
        'pipes',
        'fittings',
        'locks',
        'fasteners',
        'electrical_components',
        'plumbing',
        'hardware',
    ],

    # Categories allowing tolerance in specifications
    'tolerant_categories': [
        'furniture',           # ±5% tolerance (20cm vs 21cm acceptable)
        'paint',              # ±10% volume tolerance
        'construction',       # ±3% material tolerance
        'decoration',         # Looser tolerances
    ],

    # Critical attributes to check per category
    # These determine which specs must match for each product type
    'critical_attributes': {
        'tools': ['dimensions', 'size', 'voltage', 'power'],
        'hand_tools': ['dimensions', 'size'],
        'power_tools': ['voltage', 'power', 'dimensions'],
        'pipes': ['dimensions', 'class', 'grade'],
        'fittings': ['dimensions', 'size', 'class'],
        'locks': ['dimensions', 'size'],
        'fasteners': ['dimensions', 'size'],
        'electronics': ['voltage', 'power'],
        'electrical_components': ['voltage', 'power', 'dimensions'],
        'paint': ['capacity', 'volume'],
        'furniture': ['dimensions'],
        'construction': ['dimensions', 'material'],
    },

    # Tolerance percentages by category type
    # strict: 0% tolerance (exact match required)
    # moderate: ±5% tolerance (furniture dimensions)
    # lenient: ±10% tolerance (paint volumes)
    'tolerance_percent': {
        'strict': 0,      # Tools, pipes, locks - exact match
        'moderate': 5,    # Furniture - small tolerance
        'lenient': 10,    # Paint, construction materials
    },

    # Pre-ranking score adjustment
    # Apply penalty/bonus to candidate scores based on spec compatibility
    'pre_ranking_penalty': 0.5,           # Multiply score by 0.5 if specs incompatible
    'exact_spec_match_bonus': 1.1,        # Multiply score by 1.1 if specs exact match

    # Auto-validation integration
    'auto_reject_on_mismatch': True,      # Auto-reject if specs incompatible
    'skip_llm_on_mismatch': True,         # Skip LLM validation if specs clearly incompatible
}


def get_specification_config():
    """
    Get specification matching configuration.

    Returns:
        dict: Specification matching configuration settings

    Examples:
        >>> config = get_specification_config()
        >>> strict_cats = config['strict_categories']
        >>> # strict_cats = ['tools', 'pipes', 'locks', ...]
    """
    return SPECIFICATION_MATCHING_CONFIG.copy()


def is_strict_category(category: str) -> bool:
    """
    Check if a category requires strict specification matching.

    Args:
        category: Product category name

    Returns:
        bool: True if category requires exact spec match

    Examples:
        >>> is_strict_category('tools')
        True
        >>> is_strict_category('furniture')
        False
    """
    return category in SPECIFICATION_MATCHING_CONFIG['strict_categories']


# Ensemble Similarity Configuration
# Enables multi-algorithm similarity scoring for improved precision and recall
# Combines TF-IDF cosine similarity, Jaccard similarity, and sequence matching
# Expected impact: Precision 30% → 60%, Recall 80% → 90%, F1 43.6% → 72%
ENSEMBLE_SIMILARITY = {
    'enabled': True,                    # Enable ensemble similarity scoring
    'weights': {
        'cosine': 0.4,                 # TF-IDF cosine similarity (semantic matching)
        'jaccard': 0.3,                # Token-based Jaccard similarity (word reordering)
        'sequence': 0.3,               # Character-level sequence matching (typos/variations)
    },
    'use_for_fields': ['product_name', 'description', 'category'],  # Fields to apply ensemble to
    'fallback_to_fuzzy': True,         # Fall back to rapidfuzz if ensemble fails

    # Model number bonus scoring
    'model_match_bonus': 10,           # Bonus percentage when model numbers match exactly
    'apply_model_bonus': True,         # Enable model number bonus feature
}


def get_ensemble_config():
    """
    Get ensemble similarity configuration.

    Returns:
        dict: Ensemble similarity configuration settings

    Examples:
        >>> config = get_ensemble_config()
        >>> weights = config['weights']
        >>> # weights = {'cosine': 0.4, 'jaccard': 0.3, 'sequence': 0.3}
    """
    return ENSEMBLE_SIMILARITY.copy()


def get_ensemble_weights():
    """
    Get ensemble similarity algorithm weights.

    Returns:
        dict: Weights for cosine, jaccard, and sequence algorithms
    """
    return ENSEMBLE_SIMILARITY['weights'].copy()


# =============================================================================
# TIERED MATCHING STRATEGY CONFIGURATION
# =============================================================================
# Configuration for tiered matching strategy that prioritizes fast, high-confidence
# matches before falling back to slower methods.
#
# Tier 1 (Exact Match): Check SKU, product code, barcode for exact matches
# Tier 2 (Vector Search): Use pgvector semantic similarity for fast, accurate matching
# Tier 3 (Fuzzy Fallback): Traditional fuzzy matching for edge cases
#
# Expected performance: <30 seconds for 20 products (vs 3+ minutes with fuzzy-first)
# Expected tier distribution: Tier 1 (30%), Tier 2 (60%), Tier 3 (10%)
# =============================================================================

TIERED_MATCHING_CONFIG = {
    # Enable tiered matching strategy (default: True)
    'enabled': True,

    # Enable/disable individual tiers
    'tier1_enabled': True,  # Exact match tier
    'tier2_enabled': True,  # Vector search tier
    'tier3_enabled': True,  # Fuzzy fallback tier

    # Early exit: stop processing once a tier finds matches (default: True)
    'early_exit': True,

    # Union approach: combine candidates from all tiers instead of early exit
    # When True, runs all tiers and merges candidates by product_key
    # NOTE: Testing showed union HURT recall (52% vs 84%) - likely due to merge logic issues
    # The issue may be that tier2 vector candidates replace better tier3 fuzzy candidates
    # TODO: Investigate and fix union implementation before re-enabling
    'use_union': False,  # DISABLED - early exit works better currently

    # Tier boost multipliers for union approach (higher tier = higher precision)
    'tier1_boost': 1.20,  # 20% boost for exact matches
    'tier2_boost': 1.10,  # 10% boost for vector matches
    'tier3_boost': 1.00,  # No boost for fuzzy matches (baseline)

    # Tier 1: Exact Match Configuration
    # Fields to check for exact matches after field-specific normalization
    # Note: Uses exact_match_normalizer.py (field-specific) instead of
    #       text_normalizer.py (fuzzy matching) for better precision
    'tier1_exact_fields': ['sku', 'product_code', 'barcode', 'model'],

    # Enable composite matching (brand + model combination)
    # This helps catch products with same brand+model but different SKUs
    'tier1_composite_matching': True,

    # Include dimensions in composite matching (brand + model + dimension)
    # More precise but may miss valid matches with minor size differences
    'tier1_include_dimensions': False,

    # Tier 2: Vector Search Configuration
    'tier2_vector_limit': 10,        # Max vector search results
    'tier2_vector_threshold': 0.80,  # Min similarity for vector matches (0-1 scale)

    # Tier 3: Fuzzy Fallback Configuration
    # Reuses MINIMUM_CONFIDENCE_THRESHOLD for fuzzy matches (0-100 scale)
    'tier3_fuzzy_threshold': 30,  # Min similarity for fuzzy matches (0-100 scale)
}


def get_tiered_config():
    """
    Get tiered matching strategy configuration.

    Returns:
        dict: Tiered matching configuration with tier settings and thresholds

    Example:
        >>> config = get_tiered_config()
        >>> if config['enabled'] and config['tier2_enabled']:
        ...     # Use vector search tier
        ...     threshold = config['tier2_vector_threshold']
    """
    return TIERED_MATCHING_CONFIG.copy()


def validate_config():
    """
    Validate the configuration settings.

    Raises:
        AssertionError: If configuration is invalid
    """
    # Check weights sum to 100
    total_weight = sum(MATCHING_WEIGHTS.values())
    assert total_weight == 100, f"Matching weights sum to {total_weight}, must be 100"

    # Check threshold is valid
    assert 0 <= MINIMUM_CONFIDENCE_THRESHOLD <= 100, "Confidence threshold must be 0-100"

    # Check fuzzy thresholds are valid
    for key, value in FUZZY_MATCHING.items():
        if key.startswith('min_') and key.endswith('_similarity'):
            assert 0 <= value <= 100, f"{key} must be 0-100"

    # Check dimension tolerance is reasonable
    assert 0 <= DIMENSION_MATCHING['tolerance_percent'] <= 50, "Dimension tolerance must be 0-50%"

    # Validate retailer-specific configurations
    for retailer, config in RETAILER_SPECIFIC_CONFIG.items():
        # Validate weights sum to 100
        if 'weights' in config:
            total = sum(config['weights'].values())
            assert total == 100, f"{retailer} weights sum to {total}, must be 100"

        # Validate fuzzy thresholds
        if 'fuzzy_matching' in config:
            for key, value in config['fuzzy_matching'].items():
                if key.startswith('min_') and key.endswith('_similarity'):
                    assert 0 <= value <= 100, f"{retailer} {key} must be 0-100"

    # Validate ensemble similarity weights sum to 1.0
    if ENSEMBLE_SIMILARITY['enabled']:
        ensemble_weights = ENSEMBLE_SIMILARITY['weights']
        weight_sum = sum(ensemble_weights.values())
        assert abs(weight_sum - 1.0) < 0.01, \
            f"Ensemble weights must sum to 1.0 (got {weight_sum}). " \
            f"Weights: {ensemble_weights}"
        assert 0 <= ENSEMBLE_SIMILARITY['model_match_bonus'] <= 20, \
            "Model match bonus must be 0-20%"

    # Validate tiered matching configuration
    if TIERED_MATCHING_CONFIG['enabled']:
        # Validate vector threshold (0-1 scale)
        tier2_threshold = TIERED_MATCHING_CONFIG['tier2_vector_threshold']
        assert 0 <= tier2_threshold <= 1.0, \
            f"tier2_vector_threshold must be 0-1 (got {tier2_threshold})"

        # Validate fuzzy threshold (0-100 scale)
        tier3_threshold = TIERED_MATCHING_CONFIG['tier3_fuzzy_threshold']
        assert 0 <= tier3_threshold <= 100, \
            f"tier3_fuzzy_threshold must be 0-100 (got {tier3_threshold})"

        # Validate vector limit is positive
        tier2_limit = TIERED_MATCHING_CONFIG['tier2_vector_limit']
        assert tier2_limit > 0, \
            f"tier2_vector_limit must be positive (got {tier2_limit})"

        # Validate exact match fields are not empty
        tier1_fields = TIERED_MATCHING_CONFIG['tier1_exact_fields']
        assert len(tier1_fields) > 0, "tier1_exact_fields cannot be empty"

    # Validate specification matching configuration
    if SPECIFICATION_MATCHING_CONFIG['enabled']:
        # Validate strict categories list is not empty
        strict_cats = SPECIFICATION_MATCHING_CONFIG['strict_categories']
        assert len(strict_cats) > 0, "strict_categories cannot be empty"

        # Validate tolerance percentages
        tolerances = SPECIFICATION_MATCHING_CONFIG['tolerance_percent']
        for key, value in tolerances.items():
            assert 0 <= value <= 20, f"tolerance_percent[{key}] must be 0-20% (got {value})"

        # Validate pre-ranking penalty/bonus multipliers
        penalty = SPECIFICATION_MATCHING_CONFIG['pre_ranking_penalty']
        assert 0 <= penalty <= 1.0, f"pre_ranking_penalty must be 0-1.0 (got {penalty})"

        bonus = SPECIFICATION_MATCHING_CONFIG['exact_spec_match_bonus']
        assert 1.0 <= bonus <= 2.0, f"exact_spec_match_bonus must be 1.0-2.0 (got {bonus})"

    print("Configuration validation passed ✓")
    print(f"Retailer-specific configs validated for: {', '.join(RETAILER_SPECIFIC_CONFIG.keys())}")


if __name__ == '__main__':
    # Validate configuration when run directly
    validate_config()

    # Print configuration summary
    print("\n=== Matching Configuration Summary ===")
    print("\nField Weights:")
    for field, weight in MATCHING_WEIGHTS.items():
        print(f"  {field:20s}: {weight:3d}%")

    print(f"\nMinimum Confidence Threshold: {MINIMUM_CONFIDENCE_THRESHOLD}%")
    print(f"Fuzzy Algorithm: {FUZZY_MATCHING['algorithm']}")
    print(f"\nRetailers: {', '.join(RETAILERS)}")
    print(f"Max matches per product: {OUTPUT_CONFIG['max_matches_per_product']}")
