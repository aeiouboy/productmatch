#!/usr/bin/env python3
"""
Check and Display RPC Function Information
This helps identify duplicate RPC functions in Supabase
"""

import sys
sys.path.insert(0, '..')

from database.supabase_client import SupabaseClient
import json

def check_rpc_functions():
    """Check for duplicate RPC functions"""

    print("=" * 80)
    print("RPC FUNCTION CHECK")
    print("=" * 80)

    client = SupabaseClient()

    # Try to call the function with minimal parameters to see which version responds
    print("\n1. Testing basic 4-parameter call:")
    try:
        result = client.client.rpc('find_similar_products', {
            'query_embedding': [0.1] * 384,
            'match_threshold': 0.5,
            'match_count': 1,
            'excluded_retailer': 'test'
        }).execute()
        print("   ✅ Basic call successful")
    except Exception as e:
        print(f"   ❌ Basic call failed: {e}")

    print("\n2. Testing extended 6-parameter call:")
    try:
        result = client.client.rpc('find_similar_products', {
            'query_embedding': [0.1] * 384,
            'match_threshold': 0.5,
            'match_count': 1,
            'excluded_retailer': 'test',
            'included_retailers': ['HomePro'],
            'excluded_retailers': ['DoHome']
        }).execute()
        print("   ✅ Extended call successful")
    except Exception as e:
        print(f"   ❌ Extended call failed: {e}")

    print("\n" + "=" * 80)
    print("DIAGNOSIS:")
    print("=" * 80)
    print("""
If both calls succeeded, you have duplicate functions with different signatures.
This causes the 'PGRST203' error we're seeing.

TO FIX:
1. Go to Supabase Dashboard → SQL Editor
2. Run the fix script: apps/database/fix_duplicate_rpc_functions.sql
3. This will:
   - Show all versions of the function
   - Drop ALL versions
   - Recreate only the correct version
   - Verify the fix

After running the SQL script, test again with:
   python3 apps/database/check_rpc_functions.py
""")

if __name__ == "__main__":
    check_rpc_functions()