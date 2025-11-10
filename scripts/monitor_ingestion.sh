#!/bin/bash
# Monitor product ingestion progress and 403 error rate
# Usage: ./scripts/monitor_ingestion.sh

set -e

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$PROJECT_ROOT"

echo "========================================================================"
echo "PRODUCT INGESTION MONITOR"
echo "========================================================================"
echo ""

# Activate virtual environment
source venv/bin/activate

# Check if ingestion is running
PID=$(ps aux | grep "product_ingestion.py" | grep -v grep | awk '{print $2}' | head -1)

if [ -z "$PID" ]; then
    echo "No ingestion process running"
    exit 0
fi

echo "Ingestion Process: PID $PID"
ps -p $PID -o etime,pid,command | tail -1
echo ""

# Monitor progress
python3 << 'EOF'
from supabase import create_client
import os
from dotenv import load_dotenv
import time

# Load environment variables with explicit path
load_dotenv(dotenv_path='.env', verbose=False)
url = os.getenv('NEXT_PUBLIC_SUPABASE_URL')
key = os.getenv('SUPABASE_SERVICE_ROLE_KEY')
client = create_client(url, key)

print("Monitoring database updates (refresh every 5 seconds)...")
print("Press Ctrl+C to stop")
print("")

try:
    while True:
        # Get counts
        total_resp = client.table('products').select('id', count='exact').execute()
        total = total_resp.count

        # Check if image_embedding column exists
        sample = client.table('products').select('*').limit(1).execute()
        has_image_col = 'image_embedding' in sample.data[0] if sample.data else False

        if has_image_col:
            image_resp = client.table('products').select('id', count='exact').not_.is_('image_embedding', 'null').execute()
            with_images = image_resp.count

            coverage = (with_images / total * 100) if total > 0 else 0
            missing = total - with_images
            error_rate = 100 - coverage

            # Status indicator
            if error_rate < 20:
                status = "✓ EXCELLENT"
            elif error_rate < 35:
                status = "✓ GOOD"
            elif error_rate < 50:
                status = "⚠️  MODERATE"
            else:
                status = "⚠️  HIGH"

            print(f"\rTotal: {total:,} | With Images: {with_images:,} ({coverage:.1f}%) | Missing: {missing:,} | Est. 403 Rate: ~{error_rate:.1f}% {status}", end="", flush=True)
        else:
            print(f"\rTotal: {total:,} | Text-only ingestion (no image column)", end="", flush=True)

        time.sleep(5)

except KeyboardInterrupt:
    print("\n\nMonitoring stopped")
    print("")

    # Final summary
    if has_image_col:
        print("=" * 70)
        print("FINAL SUMMARY")
        print("=" * 70)
        print(f"Total products: {total:,}")
        print(f"With image embeddings: {with_images:,} ({coverage:.1f}%)")
        print(f"Missing images: {missing:,} ({error_rate:.1f}%)")
        print(f"Estimated 403 error rate: ~{error_rate:.1f}%")
        print("")

        if error_rate < 20:
            print("✓ Excellent! New rate limits are working very well")
        elif error_rate < 35:
            print("✓ Good coverage. Rate limits are effective")
        elif error_rate < 50:
            print("⚠️  Moderate. Consider further rate limit reduction")
        else:
            print("⚠️  High error rate. May need to:")
            print("   - Further reduce rate limits in matching_config.py")
            print("   - Or set IMAGE_EMBEDDING_FALLBACK_MODE='cache_only'")
        print("=" * 70)

EOF
