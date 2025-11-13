#!/usr/bin/env python3
"""
# /// script
# requires-python = ">=3.11"
# dependencies = [
#   "rich>=13.0.0",
#   "supabase>=2.0.0",
#   "sentence-transformers>=2.2.0",
#   "torch>=2.1.0",
#   "python-dotenv>=1.0.0",
#   "rapidfuzz>=3.0.0",
#   "pillow>=10.0.0",
#   "transformers>=4.30.0",
# ]
# ///

ADW: Prepare Validation Batches

ONE-TIME SETUP: Loads products and candidates, saves to JSON.
Then Claude validates batches directly in chat.
"""

import json
import sys
import time
from pathlib import Path
from rich.console import Console
from rich.progress import track

# Add paths
sys.path.insert(0, str(Path(__file__).parent.parent))
sys.path.insert(0, str(Path(__file__).parent.parent / "apps" / "database"))

from supabase_client import SupabaseClient
from hybrid_matcher import HybridMatcher

console = Console()

# Configuration
MAX_PRODUCTS = 1000
CANDIDATES_PER_PRODUCT = 100  # Increased from 50 to retrieve more candidates
OUTPUT_FILE = "apps/output/validation_batches.json"
GROUND_TRUTH_FILE = "apps/test_awnser/ground_truth_cleaned.json"
BATCH_SIZE = 100  # Fetch products in batches to avoid rate limits
MAX_RETRIES = 3  # Retry failed requests
RETRY_DELAY = 2  # Initial delay in seconds (exponential backoff)

def fetch_products_batch(db_client, urls, max_retries=MAX_RETRIES):
    """Fetch products by URLs with retry logic."""
    for attempt in range(max_retries):
        try:
            response = db_client.client.table('products').select('*').in_('url', urls).execute()
            return response.data
        except Exception as e:
            if attempt < max_retries - 1:
                delay = RETRY_DELAY * (2 ** attempt)  # Exponential backoff
                console.print(f"[yellow]Retry {attempt + 1}/{max_retries} after {delay}s due to: {str(e)[:100]}[/yellow]")
                time.sleep(delay)
            else:
                console.print(f"[red]Failed after {max_retries} attempts: {str(e)[:200]}[/red]")
                raise
    return []

def main():
    console.print("\n[bold cyan]═══════════════════════════════════════════════════[/bold cyan]")
    console.print("[bold cyan]  ADW: Prepare Validation Batches[/bold cyan]")
    console.print("[bold cyan]═══════════════════════════════════════════════════[/bold cyan]\n")

    # Load ground truth products
    console.print(f"[cyan]Loading products from ground truth...[/cyan]")
    with open(GROUND_TRUTH_FILE, 'r', encoding='utf-8') as f:
        ground_truth = json.load(f)

    # Get unique Thai Watsadu URLs
    tw_urls = []
    seen_urls = set()
    for item in ground_truth:
        if item.get('retailer') == 'ThaiWatsadu':
            url = item.get('url', '')
            if url and url not in seen_urls:
                tw_urls.append(url)
                seen_urls.add(url)
                if len(tw_urls) >= MAX_PRODUCTS:
                    break

    console.print(f"[green]✓ Found {len(tw_urls)} Thai Watsadu products[/green]\n")

    # Initialize clients
    console.print("[cyan]Initializing Supabase and hybrid matcher...[/cyan]")
    db_client = SupabaseClient()
    matcher = HybridMatcher()
    console.print("[green]✓ Clients initialized[/green]\n")

    # Fetch products and candidates
    console.print(f"[cyan]Fetching products from Supabase in batches...[/cyan]")

    # Fetch all products in batches to avoid rate limits
    all_products = []
    for i in range(0, len(tw_urls), BATCH_SIZE):
        batch_urls = tw_urls[i:i + BATCH_SIZE]
        console.print(f"[dim]Fetching batch {i // BATCH_SIZE + 1}/{(len(tw_urls) + BATCH_SIZE - 1) // BATCH_SIZE} ({len(batch_urls)} URLs)...[/dim]")

        products = fetch_products_batch(db_client, batch_urls)
        all_products.extend(products)

        # Add small delay between batches to avoid rate limits
        if i + BATCH_SIZE < len(tw_urls):
            time.sleep(0.5)

    console.print(f"[green]✓ Fetched {len(all_products)} products from Supabase[/green]\n")

    # Create URL to product mapping for fast lookup
    products_by_url = {p['url']: p for p in all_products}

    # Process each product and get candidates
    console.print(f"[cyan]Getting candidates for each product...[/cyan]")
    batches = []

    for url in track(tw_urls, description="Processing products"):
        # Get product from mapping
        product = products_by_url.get(url)
        if not product:
            console.print(f"[yellow]Warning: Product not found in Supabase for URL: {url[:80]}[/yellow]")
            continue

        product_key = product['product_key']

        # Get candidates using hybrid matcher
        # Use min_confidence=0 to retrieve ALL candidates without filtering
        # The auto-validator and manual review will filter low-quality matches
        try:
            candidates = matcher.find_matches(
                product_key=product_key,
                limit=CANDIDATES_PER_PRODUCT,
                use_multimodal=True,
                text_weight=0.7,
                image_weight=0.3,
                included_retailers=['HomePro'],
                use_llm=False,
                min_confidence=0  # Don't filter candidates - let validator decide
            )
        except Exception as e:
            console.print(f"[yellow]Warning: Failed to get candidates for {product_key}: {str(e)[:100]}[/yellow]")
            candidates = []

        batches.append({
            'product': product,
            'candidates': candidates
        })

    # Save to file
    console.print(f"\n[cyan]Saving batches to {OUTPUT_FILE}...[/cyan]")
    output_path = Path(OUTPUT_FILE)
    output_path.parent.mkdir(exist_ok=True)

    with open(output_path, 'w', encoding='utf-8') as f:
        json.dump(batches, f, ensure_ascii=False, indent=2)

    console.print(f"[green]✓ Saved {len(batches)} products with candidates[/green]\n")

    # Summary
    total_candidates = sum(len(b['candidates']) for b in batches)
    products_with_candidates = sum(1 for b in batches if b['candidates'])

    console.print("[bold cyan]Summary:[/bold cyan]")
    console.print(f"  Total products: {len(batches)}")
    console.print(f"  Products with candidates: {products_with_candidates}")
    console.print(f"  Products without candidates: {len(batches) - products_with_candidates}")
    console.print(f"  Total candidates: {total_candidates}")
    console.print(f"  Avg candidates per product: {total_candidates / len(batches):.1f}")
    console.print()
    console.print(f"[green]✓ Ready for validation![/green]")
    console.print(f"[cyan]Next: Ask Claude to validate batches from this file[/cyan]\n")

if __name__ == "__main__":
    main()
