#!/usr/bin/env python3
"""
Verify RPC Functions Script

This script checks if all required RPC functions exist in the Supabase database.
If any are missing, it provides instructions for creating them.

Usage:
    python3 apps/database/verify_rpc_functions.py

Exit Codes:
    0 - All required RPC functions exist
    1 - One or more RPC functions are missing
    2 - Error connecting to database

Required RPC Functions:
    - find_similar_products: Text embedding similarity search
    - match_products_by_image_embedding: Image embedding similarity search
    - match_products_multimodal: Multi-modal (text + image) search
    - get_product_statistics: Database statistics

Author: Claude Code
Date: 2025-11-10
"""

import sys
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

from apps.database.supabase_client import SupabaseClient


# Required RPC functions and their descriptions
REQUIRED_FUNCTIONS = {
    'find_similar_products': 'Text embedding similarity search using combined_embedding (384-dim)',
    'match_products_by_image_embedding': 'Image embedding similarity search using CLIP embeddings (512-dim)',
    'match_products_multimodal': 'Multi-modal search combining text and image embeddings',
    'get_product_statistics': 'Database statistics including embedding coverage'
}


def check_rpc_function_exists(client: SupabaseClient, function_name: str) -> bool:
    """
    Check if an RPC function exists in the database.

    Args:
        client: SupabaseClient instance
        function_name: Name of the RPC function to check

    Returns:
        True if function exists, False otherwise
    """
    try:
        # Query pg_proc to check if function exists
        response = client.client.rpc(
            'sql',
            {
                'query': f"SELECT proname FROM pg_proc WHERE proname = '{function_name}'"
            }
        ).execute()

        # If response has data, function exists
        return bool(response.data)

    except Exception as e:
        # If sql RPC doesn't exist, try alternative method using table query
        try:
            # Try to call the function with dummy parameters to see if it exists
            # This will fail if function doesn't exist
            if function_name == 'find_similar_products':
                client.client.rpc(function_name, {
                    'query_embedding': [0.0] * 384,
                    'match_threshold': 0.7,
                    'match_count': 1,
                    'excluded_retailer': 'Thai Watsadu'
                }).execute()
                return True
            elif function_name == 'match_products_by_image_embedding':
                client.client.rpc(function_name, {
                    'query_embedding': [0.0] * 512,
                    'match_threshold': 0.7,
                    'match_count': 1,
                    'excluded_retailer': 'Thai Watsadu'
                }).execute()
                return True
            elif function_name == 'match_products_multimodal':
                client.client.rpc(function_name, {
                    'text_embedding': [0.0] * 384,
                    'image_embedding': [0.0] * 512,
                    'text_weight': 0.5,
                    'image_weight': 0.5,
                    'match_threshold': 0.7,
                    'match_count': 1,
                    'excluded_retailer': 'Thai Watsadu'
                }).execute()
                return True
            elif function_name == 'get_product_statistics':
                client.client.rpc(function_name).execute()
                return True
            else:
                return False
        except Exception:
            # Function doesn't exist or call failed
            return False


def verify_rpc_functions() -> int:
    """
    Verify all required RPC functions exist in the database.

    Returns:
        Exit code: 0 if all exist, 1 if any missing, 2 if error
    """
    print("=" * 80)
    print("Verifying Supabase RPC Functions")
    print("=" * 80)
    print()

    # Initialize client
    try:
        client = SupabaseClient()
        print(f"✓ Connected to Supabase: {client.supabase_url}")
        print()
    except Exception as e:
        print(f"✗ Failed to connect to Supabase: {e}")
        print()
        print("Solution:")
        print("  1. Check NEXT_PUBLIC_SUPABASE_URL in .env file")
        print("  2. Check NEXT_PUBLIC_SUPABASE_ANON_KEY in .env file")
        print("  3. Verify Supabase project is running")
        print()
        return 2

    # Check each required function
    missing_functions = []
    existing_functions = []

    print(f"Checking {len(REQUIRED_FUNCTIONS)} required RPC functions...")
    print()

    for function_name, description in REQUIRED_FUNCTIONS.items():
        exists = check_rpc_function_exists(client, function_name)

        if exists:
            print(f"  ✓ {function_name}")
            print(f"    {description}")
            existing_functions.append(function_name)
        else:
            print(f"  ✗ {function_name} [MISSING]")
            print(f"    {description}")
            missing_functions.append(function_name)
        print()

    # Print summary
    print("=" * 80)
    print("Summary")
    print("=" * 80)
    print()
    print(f"Total functions checked: {len(REQUIRED_FUNCTIONS)}")
    print(f"Existing: {len(existing_functions)}")
    print(f"Missing: {len(missing_functions)}")
    print()

    if missing_functions:
        print("⚠️  WARNING: Missing RPC functions detected!")
        print()
        print("Impact:")
        print("  - Vector search will fall back to Python calculation")
        print("  - This causes HTTP 500 timeouts when processing 10,000+ products")
        print("  - Performance degradation: 100x+ slower")
        print()
        print("Solution:")
        print("  1. Open Supabase SQL Editor:")
        print("     https://supabase.com/dashboard → Your Project → SQL Editor → New Query")
        print()
        print("  2. Copy contents of this migration file:")
        print("     apps/database/migrations/create_rpc_function_find_similar_products.sql")
        print()
        print("  3. Paste into SQL Editor and click 'Run'")
        print()
        print("  4. Verify functions were created:")
        print("     python3 apps/database/verify_rpc_functions.py")
        print()
        print("Missing functions:")
        for func in missing_functions:
            print(f"  - {func}")
        print()
        return 1
    else:
        print("✓ All required RPC functions exist!")
        print()
        print("You can now use:")
        print("  - Vector similarity search (apps/database/vector_search.py)")
        print("  - Hybrid matching (apps/database/hybrid_matcher.py)")
        print("  - Batch hybrid matching (apps/database/batch_hybrid_matcher.py)")
        print("  - Multi-modal search (--multimodal flag)")
        print()
        return 0


def main():
    """Main entry point."""
    try:
        exit_code = verify_rpc_functions()
        sys.exit(exit_code)
    except KeyboardInterrupt:
        print("\n\nInterrupted by user")
        sys.exit(1)
    except Exception as e:
        print(f"\n\nUnexpected error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(2)


if __name__ == '__main__':
    main()
