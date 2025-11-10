#!/usr/bin/env python3
"""
Monitor product ingestion progress and image embedding coverage.
Usage: python3 scripts/monitor_ingestion.py
"""

import os
import sys
import time
import subprocess
from pathlib import Path

# Add project root to path
PROJECT_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(PROJECT_ROOT))
os.chdir(PROJECT_ROOT)

from dotenv import load_dotenv
from supabase import create_client

# Load environment variables
load_dotenv()

def check_process():
    """Check if ingestion process is running."""
    result = subprocess.run(
        ['ps', 'aux'],
        capture_output=True,
        text=True
    )

    for line in result.stdout.split('\n'):
        if 'product_ingestion.py' in line and 'grep' not in line:
            parts = line.split()
            pid = parts[1]

            # Get elapsed time
            ps_result = subprocess.run(
                ['ps', '-p', pid, '-o', 'etime'],
                capture_output=True,
                text=True
            )
            elapsed = ps_result.stdout.strip().split('\n')[-1].strip()

            return pid, elapsed

    return None, None

def main():
    print("=" * 70)
    print("PRODUCT INGESTION MONITOR")
    print("=" * 70)
    print()

    # Check for running process
    pid, elapsed = check_process()

    if not pid:
        print("No ingestion process running")
        return

    print(f"Ingestion Process: PID {pid}")
    print(f"Running for: {elapsed}")
    print()

    # Connect to database
    url = os.getenv('NEXT_PUBLIC_SUPABASE_URL')
    key = os.getenv('SUPABASE_SERVICE_ROLE_KEY')

    if not url or not key:
        print("Error: Missing Supabase credentials in .env")
        return

    client = create_client(url, key)

    print("Monitoring database updates (refresh every 5 seconds)...")
    print("Press Ctrl+C to stop")
    print()

    try:
        last_count = 0
        while True:
            # Get counts
            total_resp = client.table('products').select('id', count='exact').execute()
            total = total_resp.count

            image_resp = client.table('products').select('id', count='exact').not_.is_('image_embedding', 'null').execute()
            with_images = image_resp.count

            coverage = (with_images / total * 100) if total > 0 else 0
            missing = total - with_images
            error_rate = 100 - coverage

            # Detect changes
            delta = with_images - last_count
            delta_str = f"(+{delta})" if delta > 0 else ""
            last_count = with_images

            # Status indicator
            if error_rate < 20:
                status = "✓ EXCELLENT"
            elif error_rate < 35:
                status = "✓ GOOD"
            elif error_rate < 50:
                status = "⚠️  MODERATE"
            else:
                status = "⚠️  HIGH"

            print(f"\rTotal: {total:,} | Images: {with_images:,} {delta_str} ({coverage:.1f}%) | Missing: {missing:,} | Est. 403 Rate: ~{error_rate:.1f}% {status}", end="", flush=True)

            time.sleep(5)

    except KeyboardInterrupt:
        print("\n")
        print()

        # Final summary
        print("=" * 70)
        print("FINAL SUMMARY")
        print("=" * 70)
        print(f"Total products: {total:,}")
        print(f"With image embeddings: {with_images:,} ({coverage:.1f}%)")
        print(f"Missing images: {missing:,} ({error_rate:.1f}%)")
        print()

        if error_rate < 20:
            print("✓ Excellent! New rate limits (1.0 req/s) working very well")
        elif error_rate < 35:
            print("✓ Good coverage. Rate limits are effective")
        elif error_rate < 50:
            print("⚠️  Moderate. Consider further rate limit reduction")
        else:
            print("⚠️  High error rate. Recommendations:")
            print("   - Check logs for 403 errors")
            print("   - Consider reducing rate limits further")
            print("   - Or set IMAGE_EMBEDDING_FALLBACK_MODE='cache_only'")

        print("=" * 70)

if __name__ == '__main__':
    main()
