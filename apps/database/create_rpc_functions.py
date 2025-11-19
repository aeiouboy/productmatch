#!/usr/bin/env python3
"""
Create RPC Functions in Supabase
This script creates the necessary RPC functions for vector search to work properly.
Without these functions, the system falls back to fetching ALL products which causes timeouts.
"""

import sys
sys.path.insert(0, '..')  # Add parent directory to path

from database.supabase_client import SupabaseClient
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def create_rpc_functions():
    """Create the RPC functions needed for vector search"""

    client = SupabaseClient()

    # Read the SQL migration file
    with open('migrations/create_rpc_function_find_similar_products.sql', 'r') as f:
        sql = f.read()

    # Split the SQL into individual statements (by double newline and CREATE statements)
    statements = []
    current = []

    for line in sql.split('\n'):
        if line.strip().startswith('CREATE') and current:
            # Save previous statement
            statements.append('\n'.join(current))
            current = [line]
        elif line.strip().startswith('SELECT') and 'FROM pg_proc' in line and current:
            # Skip verification queries
            continue
        else:
            current.append(line)

    if current:
        statements.append('\n'.join(current))

    # Filter to only CREATE statements
    create_statements = [s for s in statements if 'CREATE OR REPLACE FUNCTION' in s]

    print(f"Found {len(create_statements)} CREATE FUNCTION statements to execute")

    # Unfortunately, Supabase Python client doesn't support raw SQL execution
    # We need to use the Supabase Dashboard SQL Editor

    print("\n" + "="*80)
    print("IMPORTANT: Manual Step Required!")
    print("="*80)
    print("\nThe Supabase Python client doesn't support raw SQL execution.")
    print("You need to create the RPC functions manually:")
    print("\n1. Open your Supabase Dashboard")
    print("2. Go to SQL Editor → New Query")
    print("3. Copy and paste the contents of:")
    print("   apps/database/migrations/create_rpc_function_find_similar_products.sql")
    print("4. Click 'Run'")
    print("\nAlternatively, you can use the Supabase CLI:")
    print("   supabase db push apps/database/migrations/create_rpc_function_find_similar_products.sql")
    print("\n" + "="*80)

    # Test if functions exist
    print("\nChecking current status...")
    try:
        result = client.client.rpc('find_similar_products', {
            'query_embedding': [0.1] * 384,
            'match_threshold': 0.5,
            'match_count': 1
        }).execute()
        print("✅ RPC function find_similar_products already exists!")
    except Exception as e:
        if 'could not find function' in str(e) or 'function' in str(e).lower():
            print("❌ RPC function find_similar_products NOT FOUND - Please create it")
        else:
            print(f"⚠️ Unexpected error: {e}")

if __name__ == "__main__":
    create_rpc_functions()