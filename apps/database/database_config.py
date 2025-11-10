"""
Database Configuration Module
Provides configuration for Supabase connection, embedding models, and batch processing.
"""

import os
from typing import Optional
from dotenv import load_dotenv

# Load environment variables
load_dotenv()


class DatabaseConfig:
    """Configuration for Supabase and pgvector operations."""

    # Supabase connection settings
    SUPABASE_URL: str = os.getenv("NEXT_PUBLIC_SUPABASE_URL", "")
    SUPABASE_ANON_KEY: str = os.getenv("NEXT_PUBLIC_SUPABASE_ANON_KEY", "")
    SUPABASE_SERVICE_ROLE_KEY: str = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "")

    # Embedding model configuration
    EMBEDDING_MODEL_NAME: str = "paraphrase-multilingual-MiniLM-L12-v2"
    EMBEDDING_DIMENSION: int = 384  # Output dimension of the model
    EMBEDDING_BATCH_SIZE: int = 32  # Batch size for embedding generation

    # Image embedding configuration (CLIP)
    CLIP_MODEL_NAME: str = "openai/clip-vit-base-patch32"  # CLIP model for image embeddings
    IMAGE_EMBEDDING_DIMENSION: int = 512  # CLIP ViT-B/32 embedding dimension
    IMAGE_EMBEDDING_BATCH_SIZE: int = 16  # Smaller batch due to image processing overhead
    ENABLE_IMAGE_EMBEDDINGS: bool = True  # Feature flag for image embeddings
    IMAGE_EMBEDDING_FALLBACK_MODE: str = "best_effort"  # Fallback mode: "skip", "cache_only", "best_effort"
    #
    # FALLBACK MODE DOCUMENTATION:
    # - "skip": Completely skip image embeddings on any failure
    #   Use when: Image fetching is completely broken, you want to fail fast
    #   Behavior: Any error during image embedding generation will skip ALL image embeddings
    #
    # - "cache_only": Only use cached embeddings, don't fetch new images
    #   Use when: 403 error rate is consistently high (>30%), anti-bot detection too aggressive
    #   Behavior: Only embeddings that exist in cache will be used, no new HTTP requests
    #   Recommendation: Use when you see persistent 403 errors despite conservative rate limits
    #
    # - "best_effort": Try to fetch images but continue on failures (default)
    #   Use when: Normal operations, some failures are expected and acceptable
    #   Behavior: Continue processing even if some images fail to fetch
    #   Target: >80% success rate for new images, <5% 403 error rate

    # Device configuration for model inference
    EMBEDDING_DEVICE: str = "cpu"  # Options: "cpu", "cuda", "mps" (Apple Silicon)

    # Vector search configuration
    VECTOR_SIMILARITY_THRESHOLD: float = 0.7  # Minimum similarity score (0-1)
    VECTOR_SEARCH_LIMIT: int = 50  # Maximum number of results

    # Database operation settings
    DB_INSERT_BATCH_SIZE: int = 100  # Batch size for inserting products
    DB_CONNECTION_TIMEOUT: int = 30  # Connection timeout in seconds
    DB_MAX_RETRIES: int = 3  # Maximum retry attempts for failed operations
    DB_RETRY_DELAY: int = 2  # Delay between retries in seconds

    # Hybrid matching configuration
    HYBRID_VECTOR_WEIGHT: float = 0.4  # Weight for vector similarity in hybrid scoring
    HYBRID_FUZZY_WEIGHT: float = 0.4  # Weight for fuzzy matching in hybrid scoring
    HYBRID_LLM_WEIGHT: float = 0.2  # Weight for LLM validation in hybrid scoring

    # Multi-modal matching configuration (text + image embeddings)
    MULTIMODAL_TEXT_WEIGHT: float = 0.5  # Weight for text embedding similarity
    MULTIMODAL_IMAGE_WEIGHT: float = 0.5  # Weight for image embedding similarity
    MULTIMODAL_REQUIRE_IMAGE: bool = False  # Require both products to have images (strict mode)
    MULTIMODAL_FALLBACK_TO_TEXT: bool = True  # Fall back to text-only if image missing

    # LLM validation thresholds
    LLM_MIN_CONFIDENCE: float = 0.5  # Minimum confidence to trigger LLM validation
    LLM_MAX_CONFIDENCE: float = 0.8  # Maximum confidence to skip LLM validation

    # Caching configuration
    ENABLE_EMBEDDING_CACHE: bool = True
    EMBEDDING_CACHE_DIR: str = "apps/.cache/embeddings"
    IMAGE_EMBEDDING_CACHE_DIR: str = "apps/.cache/image_embeddings"

    # Batch Processing Performance Configuration
    # Number of parallel workers for batch processing (default: 4)
    # Recommendation: Set to CPU count for I/O-bound operations, reduce for Supabase free tier
    # Note: Supabase free tier has 15 max connections - keep workers <= 4 to avoid exhaustion
    # OPTIMIZATION: Reduced from 8 to 2 to minimize model reloading overhead
    # With CLIP + embeddings, each worker uses ~1.5GB RAM and 3-4s to initialize
    # 2 workers = better balance between parallelism and initialization overhead
    BATCH_PARALLEL_WORKERS: int = 2

    # Save checkpoint every N products processed
    # Too frequent (10): High I/O overhead, slower processing
    # Too infrequent (1000): Large data loss on interruption
    # Recommended: 100 products (~30 seconds of work)
    # OPTIMIZATION: Increased to 200 to reduce checkpoint file I/O (49 files @ 76MB each = 3.3GB!)
    BATCH_CHECKPOINT_INTERVAL: int = 200

    # Enable incremental processing (only process changed/new products)
    # When enabled, uses content hashing to detect changes since last run
    # Significant speedup for re-runs with minimal changes (5-10x faster)
    BATCH_ENABLE_INCREMENTAL: bool = True

    # Reprocess products older than this TTL (seconds)
    # Default: 86400 = 24 hours
    # Products with unchanged hashes older than TTL will be reprocessed
    # Set to 0 to disable TTL (only hash-based change detection)
    BATCH_INCREMENTAL_TTL: int = 86400

    # Update progress display every N products
    # Lower values: More responsive UI, higher overhead
    # Higher values: Less responsive, lower overhead
    # Recommended: 10 for good balance
    BATCH_PROGRESS_UPDATE_INTERVAL: int = 10

    # Logging
    LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO")

    @classmethod
    def validate(cls) -> bool:
        """
        Validate that all required configuration is present.

        Returns:
            bool: True if configuration is valid, False otherwise
        """
        if not cls.SUPABASE_URL:
            raise ValueError("NEXT_PUBLIC_SUPABASE_URL is not set in environment variables")

        if not cls.SUPABASE_ANON_KEY:
            raise ValueError("NEXT_PUBLIC_SUPABASE_ANON_KEY is not set in environment variables")

        if not cls.SUPABASE_URL.startswith("https://"):
            raise ValueError(f"Invalid SUPABASE_URL: {cls.SUPABASE_URL}")

        return True

    @classmethod
    def get_service_role_key(cls) -> Optional[str]:
        """
        Get service role key if available (for admin operations).

        Returns:
            Optional[str]: Service role key or None if not set
        """
        return cls.SUPABASE_SERVICE_ROLE_KEY or None

    @classmethod
    def get_embedding_cache_path(cls, cache_key: str) -> str:
        """
        Get file path for cached embedding.

        Args:
            cache_key: Unique identifier for cached embedding

        Returns:
            str: Full path to cache file
        """
        os.makedirs(cls.EMBEDDING_CACHE_DIR, exist_ok=True)
        return os.path.join(cls.EMBEDDING_CACHE_DIR, f"{cache_key}.npy")

    @classmethod
    def to_dict(cls) -> dict:
        """
        Convert configuration to dictionary (for logging/debugging).
        Excludes sensitive credentials.

        Returns:
            dict: Configuration as dictionary
        """
        return {
            "embedding_model": cls.EMBEDDING_MODEL_NAME,
            "embedding_dimension": cls.EMBEDDING_DIMENSION,
            "embedding_batch_size": cls.EMBEDDING_BATCH_SIZE,
            "clip_model": cls.CLIP_MODEL_NAME,
            "image_embedding_dimension": cls.IMAGE_EMBEDDING_DIMENSION,
            "image_embedding_batch_size": cls.IMAGE_EMBEDDING_BATCH_SIZE,
            "enable_image_embeddings": cls.ENABLE_IMAGE_EMBEDDINGS,
            "image_embedding_fallback_mode": cls.IMAGE_EMBEDDING_FALLBACK_MODE,
            "embedding_device": cls.EMBEDDING_DEVICE,
            "vector_similarity_threshold": cls.VECTOR_SIMILARITY_THRESHOLD,
            "vector_search_limit": cls.VECTOR_SEARCH_LIMIT,
            "db_insert_batch_size": cls.DB_INSERT_BATCH_SIZE,
            "db_connection_timeout": cls.DB_CONNECTION_TIMEOUT,
            "hybrid_vector_weight": cls.HYBRID_VECTOR_WEIGHT,
            "hybrid_fuzzy_weight": cls.HYBRID_FUZZY_WEIGHT,
            "hybrid_llm_weight": cls.HYBRID_LLM_WEIGHT,
            "multimodal_text_weight": cls.MULTIMODAL_TEXT_WEIGHT,
            "multimodal_image_weight": cls.MULTIMODAL_IMAGE_WEIGHT,
            "enable_embedding_cache": cls.ENABLE_EMBEDDING_CACHE,
            "batch_parallel_workers": cls.BATCH_PARALLEL_WORKERS,
            "batch_checkpoint_interval": cls.BATCH_CHECKPOINT_INTERVAL,
            "batch_enable_incremental": cls.BATCH_ENABLE_INCREMENTAL,
            "batch_incremental_ttl": cls.BATCH_INCREMENTAL_TTL,
            "batch_progress_update_interval": cls.BATCH_PROGRESS_UPDATE_INTERVAL,
            "log_level": cls.LOG_LEVEL,
        }


# Validate configuration on import
try:
    DatabaseConfig.validate()
except ValueError as e:
    print(f"Warning: Database configuration validation failed: {e}")
    print("Some database features may not work without proper configuration.")
