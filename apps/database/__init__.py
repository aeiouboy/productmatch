"""
Database Module for Product Matching
Provides Supabase integration with pgvector for semantic similarity search.
"""

from .database_config import DatabaseConfig
from .supabase_client import SupabaseClient
from .embedding_generator import EmbeddingGenerator
from .vector_search import VectorSearch
from .hybrid_matcher import HybridMatcher

__all__ = [
    'DatabaseConfig',
    'SupabaseClient',
    'EmbeddingGenerator',
    'VectorSearch',
    'HybridMatcher',
]
