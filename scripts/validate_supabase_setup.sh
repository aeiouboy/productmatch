#!/bin/bash
# =============================================================================
# Supabase Setup Validation Script
# =============================================================================
# Description: Validates Supabase configuration and RPC functions for vector search
# Usage: ./scripts/validate_supabase_setup.sh
# Requirements: Python 3, .env file with Supabase credentials
# =============================================================================

set -euo pipefail

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$PROJECT_ROOT"

echo -e "${BLUE}╔════════════════════════════════════════════════════════════════════╗${NC}"
echo -e "${BLUE}║          Supabase Vector Search Setup Validator                   ║${NC}"
echo -e "${BLUE}╚════════════════════════════════════════════════════════════════════╝${NC}"
echo ""

# =============================================================================
# Step 1: Check Environment Variables
# =============================================================================

echo -e "${YELLOW}[1/6] Checking environment variables...${NC}"

if [ ! -f ".env" ]; then
    echo -e "${RED}✗ .env file not found${NC}"
    echo -e "${YELLOW}→ Copy .env.sample to .env and add your credentials${NC}"
    echo ""
    echo "cp .env.sample .env"
    echo "# Then edit .env and add:"
    echo "NEXT_PUBLIC_SUPABASE_URL=https://your-project.supabase.co"
    echo "NEXT_PUBLIC_SUPABASE_ANON_KEY=your-anon-key"
    echo "SUPABASE_SERVICE_ROLE_KEY=your-service-role-key  # Optional"
    exit 1
fi

# Check if credentials are set (without displaying them)
python3 << 'PYEOF'
import os
import sys
from dotenv import load_dotenv

# Load from .env file explicitly
with open('.env') as f:
    for line in f:
        line = line.strip()
        if line and not line.startswith('#') and '=' in line:
            key, value = line.split('=', 1)
            os.environ[key] = value

supabase_url = os.getenv('NEXT_PUBLIC_SUPABASE_URL', '').strip()
supabase_anon_key = os.getenv('NEXT_PUBLIC_SUPABASE_ANON_KEY', '').strip()
supabase_service_key = os.getenv('SUPABASE_SERVICE_ROLE_KEY', '').strip()

missing = []
if not supabase_url:
    missing.append('NEXT_PUBLIC_SUPABASE_URL')
if not supabase_anon_key:
    missing.append('NEXT_PUBLIC_SUPABASE_ANON_KEY')

if missing:
    print(f"\033[0;31m✗ Missing credentials: {', '.join(missing)}\033[0m")
    print(f"\033[1;33m→ Add these to your .env file\033[0m")
    print("\nGet your credentials from:")
    print("1. Go to https://supabase.com/dashboard")
    print("2. Select your project")
    print("3. Go to Settings > API")
    print("4. Copy Project URL and anon/public key")
    sys.exit(1)

print(f"\033[0;32m✓ NEXT_PUBLIC_SUPABASE_URL: {supabase_url[:30]}...\033[0m")
print(f"\033[0;32m✓ NEXT_PUBLIC_SUPABASE_ANON_KEY: {supabase_anon_key[:20]}...{supabase_anon_key[-5:]}\033[0m")

if supabase_service_key:
    print(f"\033[0;32m✓ SUPABASE_SERVICE_ROLE_KEY: {supabase_service_key[:20]}...{supabase_service_key[-5:]}\033[0m")
else:
    print(f"\033[1;33m⚠ SUPABASE_SERVICE_ROLE_KEY: Not set (optional, but recommended for ingestion)\033[0m")

PYEOF

if [ $? -ne 0 ]; then
    exit 1
fi

echo ""

# =============================================================================
# Step 2: Check Python Dependencies
# =============================================================================

echo -e "${YELLOW}[2/6] Checking Python dependencies...${NC}"

python3 << 'PYEOF'
import sys

required = [
    ('supabase', 'Supabase Python client'),
    ('pgvector', 'pgvector Python bindings'),
    ('sentence_transformers', 'Multilingual embedding models'),
    ('psycopg2', 'PostgreSQL adapter')
]

missing = []
for module, description in required:
    try:
        __import__(module)
        print(f"\033[0;32m✓ {module:25} - {description}\033[0m")
    except ImportError:
        print(f"\033[0;31m✗ {module:25} - {description}\033[0m")
        missing.append(module)

if missing:
    print(f"\n\033[0;31m✗ Missing dependencies: {', '.join(missing)}\033[0m")
    print(f"\033[1;33m→ Install with: pip install -r requirements.txt\033[0m")
    sys.exit(1)

PYEOF

if [ $? -ne 0 ]; then
    exit 1
fi

echo ""

# =============================================================================
# Step 3: Test Supabase Connection
# =============================================================================

echo -e "${YELLOW}[3/6] Testing Supabase connection...${NC}"

python3 << 'PYEOF'
import sys
import os

# Load env vars
with open('.env') as f:
    for line in f:
        line = line.strip()
        if line and not line.startswith('#') and '=' in line:
            key, value = line.split('=', 1)
            os.environ[key] = value

try:
    from apps.database.supabase_client import SupabaseClient

    client = SupabaseClient()
    stats = client.get_statistics()

    print(f"\033[0;32m✓ Connection successful!\033[0m")
    print(f"\033[0;34m  → Total products: {stats.get('total_products', 0)}\033[0m")
    print(f"\033[0;34m  → Retailers: {stats.get('retailer_count', 0)}\033[0m")

    if stats.get('total_products', 0) == 0:
        print(f"\n\033[1;33m⚠ Database is empty - products need to be ingested\033[0m")
        print(f"\033[1;33m  → Run: python3 apps/database/product_ingestion.py --verbose\033[0m")

except Exception as e:
    print(f"\033[0;31m✗ Connection failed: {str(e)}\033[0m")
    print(f"\n\033[1;33mTroubleshooting:\033[0m")
    print("1. Verify your Supabase credentials in .env")
    print("2. Check if your Supabase project is active")
    print("3. Ensure database schema is set up")
    sys.exit(1)

PYEOF

if [ $? -ne 0 ]; then
    exit 1
fi

echo ""

# =============================================================================
# Step 4: Verify Database Schema
# =============================================================================

echo -e "${YELLOW}[4/6] Verifying database schema...${NC}"

python3 << 'PYEOF'
import sys
import os

# Load env vars
with open('.env') as f:
    for line in f:
        line = line.strip()
        if line and not line.startswith('#') and '=' in line:
            key, value = line.split('=', 1)
            os.environ[key] = value

try:
    from supabase import create_client

    url = os.getenv('NEXT_PUBLIC_SUPABASE_URL')
    key = os.getenv('NEXT_PUBLIC_SUPABASE_ANON_KEY')

    client = create_client(url, key)

    # Try to query the products table
    result = client.table('products').select('id').limit(1).execute()
    print(f"\033[0;32m✓ Products table exists\033[0m")

    # Check for vector columns
    result = client.table('products').select('combined_embedding').limit(1).execute()

    if result.data and result.data[0].get('combined_embedding'):
        print(f"\033[0;32m✓ Vector embeddings column exists and has data\033[0m")
    else:
        print(f"\033[1;33m⚠ Vector embeddings column exists but may be empty\033[0m")
        print(f"\033[1;33m  → Products may need embeddings generated\033[0m")

except Exception as e:
    error_str = str(e)
    if 'relation "products" does not exist' in error_str or 'table not found' in error_str:
        print(f"\033[0;31m✗ Products table does not exist\033[0m")
        print(f"\n\033[1;33mSetup Required:\033[0m")
        print("1. Open Supabase SQL Editor (Dashboard > SQL Editor)")
        print("2. Copy contents of apps/database/supabase_schema.sql")
        print("3. Paste and click 'Run'")
        print("\nOr run: python3 apps/database/supabase_setup.py --instructions")
    else:
        print(f"\033[0;31m✗ Schema validation failed: {error_str}\033[0m")
    sys.exit(1)

PYEOF

if [ $? -ne 0 ]; then
    exit 1
fi

echo ""

# =============================================================================
# Step 5: Verify RPC Functions (CRITICAL for Vector Search)
# =============================================================================

echo -e "${YELLOW}[5/6] Verifying RPC functions (required for fast vector search)...${NC}"

python3 apps/database/verify_rpc_functions.py 2>&1 | while IFS= read -r line; do
    if [[ $line == *"✓"* ]]; then
        echo -e "${GREEN}${line}${NC}"
    elif [[ $line == *"✗"* ]]; then
        echo -e "${RED}${line}${NC}"
    elif [[ $line == *"⚠"* ]] || [[ $line == *"WARNING"* ]]; then
        echo -e "${YELLOW}${line}${NC}"
    else
        echo "$line"
    fi
done

# Check exit code
python3 apps/database/verify_rpc_functions.py > /dev/null 2>&1
RPC_STATUS=$?

if [ $RPC_STATUS -ne 0 ]; then
    echo ""
    echo -e "${RED}✗ RPC functions are missing or incomplete${NC}"
    echo ""
    echo -e "${YELLOW}CRITICAL: Vector search will NOT work without these functions!${NC}"
    echo -e "${YELLOW}The system will fall back to fetching ALL products (10,000+) which causes timeouts.${NC}"
    echo ""
    echo -e "${YELLOW}Fix by running:${NC}"
    echo "1. Open Supabase SQL Editor (Dashboard > SQL Editor > New Query)"
    echo "2. Copy contents of: apps/database/migrations/create_rpc_function_find_similar_products.sql"
    echo "3. Paste and click 'Run'"
    echo ""
    echo -e "${YELLOW}Or use the automated script:${NC}"
    echo "python3 apps/database/create_rpc_functions.py"
    echo ""
    exit 1
fi

echo ""

# =============================================================================
# Step 6: Test Vector Search
# =============================================================================

echo -e "${YELLOW}[6/6] Testing vector search functionality...${NC}"

python3 << 'PYEOF'
import sys
import os

# Load env vars
with open('.env') as f:
    for line in f:
        line = line.strip()
        if line and not line.startswith('#') and '=' in line:
            key, value = line.split('=', 1)
            os.environ[key] = value

try:
    from apps.database.vector_search import search_similar_products

    # Test with a simple Thai query
    results = search_similar_products(query="คีม", limit=3)

    if results:
        print(f"\033[0;32m✓ Vector search working! Found {len(results)} results\033[0m")
        print(f"\033[0;34m  Sample result: {results[0].get('name', 'N/A')[:50]}...\033[0m")
    else:
        print(f"\033[1;33m⚠ Vector search returned no results\033[0m")
        print(f"\033[1;33m  → Database may be empty or embeddings not generated\033[0m")

except Exception as e:
    error_str = str(e)
    if 'No data in database' in error_str or 'total_products: 0' in error_str:
        print(f"\033[1;33m⚠ Vector search ready but database is empty\033[0m")
        print(f"\033[1;33m  → Run: python3 apps/database/product_ingestion.py --verbose\033[0m")
    else:
        print(f"\033[0;31m✗ Vector search test failed: {error_str}\033[0m")
        sys.exit(1)

PYEOF

echo ""

# =============================================================================
# Summary
# =============================================================================

echo -e "${GREEN}╔════════════════════════════════════════════════════════════════════╗${NC}"
echo -e "${GREEN}║                    ✓ All Checks Passed!                           ║${NC}"
echo -e "${GREEN}╚════════════════════════════════════════════════════════════════════╝${NC}"
echo ""
echo -e "${BLUE}Your Supabase vector search is ready to use!${NC}"
echo ""
echo -e "${YELLOW}Next Steps:${NC}"
echo ""
echo "1. Run E2E matcher with vector search:"
echo "   ./adws/adw_e2e_auto_matcher.py --retailers Boonthavorn --max-products 20 --verbose"
echo ""
echo "2. Test vector search directly:"
echo "   python3 apps/database/vector_search.py --query 'คีมล๊อค' --limit 10"
echo ""
echo "3. Run hybrid matching:"
echo "   python3 apps/database/hybrid_matcher.py --product-key 'thaiwatsadu_12345' --verbose"
echo ""
echo -e "${GREEN}Expected Tier Distribution (when working):${NC}"
echo "  • Tier 1 (Exact):  5-10% of products"
echo "  • Tier 2 (Vector): 85-90% of products ← Main matching path"
echo "  • Tier 3 (Fuzzy):  5-10% of products (fallback)"
echo ""
