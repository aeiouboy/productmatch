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

ADW: Product Matching with Claude Code + Supabase

Validates product matches using:
- Supabase for fresh data
- Vector search for candidate filtering
- Claude Code for validation
"""

import json
import sys
import os
from pathlib import Path
from rich.console import Console
from rich.progress import track
from rich.table import Table

# Import existing modules - need to add apps/database to path
sys.path.insert(0, str(Path(__file__).parent.parent))
sys.path.insert(0, str(Path(__file__).parent.parent / "apps" / "database"))

from supabase_client import SupabaseClient
from hybrid_matcher import HybridMatcher

console = Console()

# Configuration
BATCH_SIZE = 20  # Products to validate at once
MAX_PRODUCTS = 1000  # Test with 10 first to verify hybrid matching works
CANDIDATES_PER_PRODUCT = 50  # Retrieve 50 candidates (sufficient with lower threshold)
MIN_SIMILARITY_THRESHOLD = 0.15  # Lower threshold to cast wider net (15% for better recall)
OUTPUT_FILE = "apps/output/claude_validated_matches.json"
CHECKPOINT_FILE = "apps/output/.claude_matcher_checkpoint.json"

# Multi-modal weights optimized for Thai product matching
TEXT_WEIGHT = 0.7  # Favor text (Thai product names are descriptive)
IMAGE_WEIGHT = 0.3  # Secondary signal (many products lack images)

# Initialize clients once
db_client = None
hybrid_matcher = None
thai_products_cache = {}  # Cache Thai products for quick lookup

def init_clients():
    """Initialize database clients."""
    global db_client, hybrid_matcher
    if db_client is None:
        db_client = SupabaseClient()
    if hybrid_matcher is None:
        hybrid_matcher = HybridMatcher()

def get_product_by_key(product_key: str) -> dict:
    """
    Get product details by product_key.
    First checks Thai products cache, then queries Supabase.

    Args:
        product_key: Product key to fetch

    Returns:
        Product dict with all fields, or None if not found
    """
    # Check Thai products cache first
    if product_key in thai_products_cache:
        return thai_products_cache[product_key]

    # Query Supabase
    init_clients()
    product = db_client.get_product(product_key)
    return product

def load_thai_products(limit=1000):
    """
    Load Thai Watsadu products from Supabase that match ground truth.

    This ensures we validate the same products that are in ground truth for accurate metrics.
    """
    global thai_products_cache

    console.print("[cyan]Loading Thai Watsadu products from ground truth...[/cyan]")

    # Load ground truth to get the exact products to validate
    gt_file = Path("apps/test_awnser/ground_truth_cleaned.json")
    if not gt_file.exists():
        console.print("[yellow]Warning: Ground truth file not found, loading random products[/yellow]")
        init_clients()
        response = db_client.client.table('products') \
            .select('*') \
            .eq('retailer', 'Thai Watsadu') \
            .limit(limit) \
            .execute()
        products = response.data if response.data else []
        for product in products:
            thai_products_cache[product['product_key']] = product
        return products

    # Load ground truth
    with open(gt_file, 'r', encoding='utf-8') as f:
        ground_truth = json.load(f)

    # Extract Thai Watsadu URLs from ground truth (flat structure)
    tw_urls = []
    seen_urls = set()
    for item in ground_truth:
        if item.get('retailer') == 'ThaiWatsadu':
            url = item.get('url', '')
            if url and url not in seen_urls:
                tw_urls.append(url)
                seen_urls.add(url)
                if len(tw_urls) >= limit:
                    break

    console.print(f"[cyan]Found {len(tw_urls)} Thai Watsadu products in ground truth[/cyan]")

    # Fetch these products from Supabase by URL
    init_clients()
    products = []

    console.print("[cyan]Fetching products from Supabase...[/cyan]")
    for url in tw_urls:
        response = db_client.client.table('products') \
            .select('*') \
            .eq('url', url) \
            .limit(1) \
            .execute()

        if response.data:
            product = response.data[0]
            products.append(product)
            # Cache for later use
            thai_products_cache[product['product_key']] = product

    console.print(f"[green]✓ Loaded {len(products)} Thai Watsadu products from Supabase[/green]\n")

    if len(products) < len(tw_urls):
        console.print(f"[yellow]Warning: Only found {len(products)}/{len(tw_urls)} products in Supabase[/yellow]\n")

    return products

def get_hybrid_candidates(product_key, limit=100):
    """
    Get candidate matches using hybrid matching for 90% recall.

    Hybrid Strategy (NO external API calls):
    - Brand matching with fuzzy variations (ECO DOOR → ECO-DOOR)
    - Price range filtering (±30% price tolerance)
    - Category matching (only same category products)
    - Vector similarity (multimodal: text 70% + image 30%)
    - Fuzzy text matching for Thai names
    - 100 candidates for maximum recall
    """
    try:
        init_clients()

        # Use hybrid matcher with brand/price/category filtering + vector search
        # This finds same-brand products first, then similar products
        candidates = hybrid_matcher.find_matches(
            product_key=product_key,
            limit=limit,
            use_multimodal=True,
            text_weight=TEXT_WEIGHT,
            image_weight=IMAGE_WEIGHT,
            included_retailers=['HomePro', 'DoHome', 'Boonthavorn'],  # Expand to top 3 retailers for better recall
            use_llm=False  # No external API calls - we validate in this chat
        )

        console.print(f"    ✓ Found {len(candidates)} candidates (hybrid: brand + vector + fuzzy)")
        return candidates
    except Exception as e:
        console.print(f"[yellow]Warning: Hybrid search failed for {product_key}: {e}[/yellow]")
        import traceback
        console.print(f"[dim]{traceback.format_exc()}[/dim]")
        return []

def format_batch_for_claude(batch_data):
    """Format a batch of products for Claude validation."""

    output = "# Product Matching Validation Batch\n\n"

    # Configuration summary header
    output += "## Configuration\n\n"
    output += f"- **Similarity Threshold:** {MIN_SIMILARITY_THRESHOLD:.0%} (minimum vector similarity)\n"
    output += f"- **Retailers Searched:** HomePro, DoHome, Boonthavorn\n"
    output += f"- **Candidates per Product:** Up to {CANDIDATES_PER_PRODUCT} retrieved, top 30 shown\n"
    output += f"- **Multi-modal Weights:** Text {TEXT_WEIGHT:.0%}, Image {IMAGE_WEIGHT:.0%}\n\n"
    output += "---\n\n"

    output += "**Task:** Validate if these products are truly the same product, not just similar.\n\n"
    output += "**Important:** The similarity scores show why vector search retrieved these candidates, but YOU must decide if they're actual matches based on:\n"
    output += "- Same brand (accounting for naming variations)\n"
    output += "- Same model/SKU (not just similar products from same brand)\n"
    output += "- Compatible specifications (size, type, features)\n"
    output += "- Thai naming conventions (unit variations, color variants, etc.)\n\n"
    output += "For each candidate, determine:\n"
    output += "1. **Is it a valid match?** (yes/no) - Same product, not just similar\n"
    output += "2. **Confidence level** (0.0-1.0) - How certain are you?\n"
    output += "3. **Brief reasoning** - Key factors in your decision\n\n"
    output += "---\n\n"

    for i, item in enumerate(batch_data, 1):
        thai_prod = item['thai_product']
        candidates = item['candidates']

        output += f"## Product {i}: {thai_prod['name']}\n\n"
        output += f"**Key:** `{thai_prod['product_key']}`\n"
        output += f"**Brand:** {thai_prod.get('brand', 'N/A')}\n"
        output += f"**Category:** {thai_prod.get('category', 'N/A')}\n"
        output += f"**Price:** ฿{thai_prod.get('current_price', 'N/A')}\n"

        if thai_prod.get('images') and len(thai_prod['images']) > 0:
            output += f"**Image:** {thai_prod['images'][0]}\n"

        # Add URL field
        product_url = thai_prod.get('product_url', thai_prod.get('url', 'N/A'))
        output += f"**URL:** {product_url}\n"

        # Add additional product fields
        output += f"**Retailer:** {thai_prod.get('retailer', 'Thai Watsadu')}\n"
        output += f"**Model:** {thai_prod.get('model', 'N/A')}\n"
        output += f"**Dimensions:** {thai_prod.get('dimensions', 'N/A')}\n"
        output += f"**Material:** {thai_prod.get('material', 'N/A')}\n"

        # Add description snippet (truncate to 100 chars)
        description = thai_prod.get('description', '')
        if description:
            desc_snippet = description[:100] + '...' if len(description) > 100 else description
            output += f"**Description:** {desc_snippet}\n"

        # Show top 30 candidates only (for Claude validation efficiency)
        # Full 100 candidates retrieved to maximize recall, but show subset for validation
        top_candidates = candidates[:30] if len(candidates) > 30 else candidates

        output += f"\n**Candidate Matches (showing top {len(top_candidates)} of {len(candidates)}):**\n"
        output += f"*Vector search retrieved {len(candidates)} candidates with similarity ≥ {MIN_SIMILARITY_THRESHOLD:.0%}*\n\n"

        if not candidates:
            output += "*No candidates found by hybrid matcher*\n\n"
        else:
            for j, cand in enumerate(top_candidates, 1):
                output += f"### Candidate {j}\n"
                output += f"- **Name:** {cand.get('name', 'N/A')}\n"
                output += f"- **Key:** `{cand.get('product_key', 'N/A')}`\n"
                output += f"- **Brand:** {cand.get('brand', 'N/A')}\n"
                output += f"- **Price:** ฿{cand.get('current_price', 'N/A')}\n"

                # Show hybrid scores (combines vector + fuzzy + brand/price/category matching)
                hybrid_score = cand.get('hybrid_score', cand.get('confidence', 0))
                fuzzy_score = cand.get('fuzzy_score', 0)
                vector_score = cand.get('multimodal_score', cand.get('vector_score', 0))

                if hybrid_score > 0:
                    output += f"- **Hybrid Score:** {hybrid_score:.1f}% (rank #{j})\n"
                    if vector_score > 0 or fuzzy_score > 0:
                        output += f"  - Vector: {vector_score:.1%}, Fuzzy: {fuzzy_score:.1%}\n"

                if cand.get('images') and len(cand['images']) > 0:
                    output += f"- **Image:** {cand['images'][0]}\n"

                # Add URL field for candidates
                cand_url = cand.get('product_url', cand.get('url', 'N/A'))
                output += f"- **URL:** {cand_url}\n"

                # Add additional candidate fields
                output += f"- **Retailer:** {cand.get('retailer', 'N/A')}\n"
                output += f"- **Model:** {cand.get('model', 'N/A')}\n"
                output += f"- **Dimensions:** {cand.get('dimensions', 'N/A')}\n"
                output += f"- **Material:** {cand.get('material', 'N/A')}\n"

                # Add description snippet (truncate to 100 chars)
                cand_description = cand.get('description', '')
                if cand_description:
                    cand_desc_snippet = cand_description[:100] + '...' if len(cand_description) > 100 else cand_description
                    output += f"- **Description:** {cand_desc_snippet}\n"

                output += "\n"

        output += "---\n\n"

    return output

def load_checkpoint():
    """Load progress checkpoint."""
    checkpoint_path = Path(CHECKPOINT_FILE)
    if checkpoint_path.exists():
        with open(checkpoint_path, 'r', encoding='utf-8') as f:
            return json.load(f)
    return {'processed_indices': [], 'results': []}

def save_checkpoint(checkpoint_data):
    """Save progress checkpoint."""
    checkpoint_path = Path(CHECKPOINT_FILE)
    checkpoint_path.parent.mkdir(exist_ok=True)
    with open(checkpoint_path, 'w', encoding='utf-8') as f:
        json.dump(checkpoint_data, f, ensure_ascii=False, indent=2)

def save_results(batch_results_list):
    """
    Save validation results to JSON in hybrid_llm format.

    Transforms Claude validation format to hybrid_llm format for compatibility
    with existing comparison scripts.

    Args:
        batch_results_list: List of batch result objects from Claude validation

    Format transformation:
        Claude format (batch_results):
            {
                "product_index": 0,
                "product_key": "abc123",
                "validated_matches": [
                    {
                        "candidate_key": "xyz789",
                        "is_match": true,
                        "confidence": 0.85,
                        "reasoning": "..."
                    }
                ]
            }

        Hybrid_llm format (output):
            {
                "thaiwatsadu_product": {...full product object...},
                "matches": [
                    {
                        "product_key": "xyz789",
                        "name": "...",
                        "retailer": "HomePro",
                        "url": "...",
                        "hybrid_score": 85.0,  # confidence * 100
                        "confidence_score": 85.0,
                        "claude_reasoning": "...",
                        "claude_validated": true
                    }
                ]
            }
    """
    output_path = Path(OUTPUT_FILE)
    output_path.parent.mkdir(exist_ok=True)

    # Transform to hybrid_llm format
    hybrid_format = []

    for batch_result in batch_results_list:
        product_key = batch_result.get('product_key')
        validated_matches = batch_result.get('validated_matches', [])

        # Get Thai Watsadu product details
        tw_product = get_product_by_key(product_key)
        if not tw_product:
            console.print(f"[yellow]Warning: Thai product not found: {product_key}[/yellow]")
            continue

        # Build matches array (only include validated matches)
        matches = []
        for match in validated_matches:
            # Only include if is_match is True
            if not match.get('is_match', False):
                continue

            candidate_key = match.get('candidate_key')
            candidate = get_product_by_key(candidate_key)

            if not candidate:
                console.print(f"[yellow]Warning: Candidate not found: {candidate_key}[/yellow]")
                continue

            # Convert confidence (0.0-1.0) to hybrid_score (0-100)
            confidence = match.get('confidence', 0.0)
            hybrid_score = confidence * 100.0

            # Build match object with all required fields
            match_obj = {
                'product_key': candidate.get('product_key'),
                'name': candidate.get('name'),
                'brand': candidate.get('brand', ''),
                'retailer': candidate.get('retailer'),
                'url': candidate.get('url', candidate.get('product_url', '')),
                'current_price': candidate.get('current_price'),
                'original_price': candidate.get('original_price'),
                'model': candidate.get('model', ''),
                'category': candidate.get('category', ''),
                'description': candidate.get('description', ''),
                'dimensions': candidate.get('dimensions', ''),
                'material': candidate.get('material', ''),
                'color': candidate.get('color', ''),
                'images': candidate.get('images', []),
                'sku': candidate.get('sku', ''),
                'hybrid_score': hybrid_score,
                'confidence_score': hybrid_score,
                'similarity_score': hybrid_score,
                'claude_reasoning': match.get('reasoning', ''),
                'claude_validated': True,
                # Preserve any vector/fuzzy scores if available
                'vector_similarity': candidate.get('vector_similarity'),
                'fuzzy_score': candidate.get('fuzzy_score'),
                'multimodal_score': candidate.get('multimodal_score'),
            }

            matches.append(match_obj)

        # Add to hybrid format output
        hybrid_format.append({
            'thaiwatsadu_product': tw_product,
            'matches': matches
        })

    # Save to file
    with open(output_path, 'w', encoding='utf-8') as f:
        json.dump(hybrid_format, f, ensure_ascii=False, indent=2)

    console.print(f"\n[green]✓ Results saved to: {output_path} (hybrid_llm format)[/green]")
    console.print(f"[green]  Format: Compatible with compare_matches.py[/green]")
    console.print(f"[green]  Products: {len(hybrid_format)}[/green]")
    console.print(f"[green]  Total matches: {sum(len(p['matches']) for p in hybrid_format)}[/green]")

def main():
    console.print("[bold cyan]═══════════════════════════════════════════════════[/bold cyan]")
    console.print("[bold cyan]  ADW: Claude + Supabase Product Matcher[/bold cyan]")
    console.print("[bold cyan]═══════════════════════════════════════════════════[/bold cyan]\n")

    # Load checkpoint
    checkpoint = load_checkpoint()
    processed_indices = set(checkpoint['processed_indices'])
    all_results = checkpoint['results']

    if processed_indices:
        console.print(f"[yellow]Resuming from checkpoint: {len(processed_indices)} products already processed[/yellow]\n")

    # Load Thai Watsadu products
    thai_products = load_thai_products(limit=MAX_PRODUCTS)

    # Filter out already processed
    products_to_process = [
        (i, p) for i, p in enumerate(thai_products)
        if i not in processed_indices
    ]

    console.print(f"[cyan]Products to process: {len(products_to_process)}/{len(thai_products)}[/cyan]\n")

    if not products_to_process:
        console.print("[green]✓ All products already processed![/green]")
        return

    # Process in batches
    total_batches = (len(products_to_process) + BATCH_SIZE - 1) // BATCH_SIZE
    console.print(f"[cyan]Processing in {total_batches} batches of {BATCH_SIZE} products each[/cyan]\n")

    for batch_num in range(total_batches):
        start_idx = batch_num * BATCH_SIZE
        end_idx = min(start_idx + BATCH_SIZE, len(products_to_process))
        batch = products_to_process[start_idx:end_idx]

        console.print(f"\n[bold cyan]━━━ Batch {batch_num + 1}/{total_batches} ━━━[/bold cyan]\n")

        # Prepare batch data
        batch_data = []
        for prod_idx, thai_prod in batch:
            # Get hybrid candidates (brand + price + category + vector + fuzzy)
            console.print(f"  Fetching candidates for: {thai_prod['name'][:60]}...")
            candidates = get_hybrid_candidates(
                thai_prod['product_key'],
                limit=CANDIDATES_PER_PRODUCT
            )

            batch_data.append({
                'index': prod_idx,
                'thai_product': thai_prod,
                'candidates': candidates
            })

        console.print()

        # Format for Claude
        batch_prompt = format_batch_for_claude(batch_data)

        # Save prompt to file for reference
        prompt_file = f"apps/output/.claude_prompts/batch_{batch_num+1:03d}.md"
        Path(prompt_file).parent.mkdir(parents=True, exist_ok=True)
        with open(prompt_file, 'w', encoding='utf-8') as f:
            f.write(batch_prompt)

        # Display prompt
        console.print("[yellow]" + "═" * 80 + "[/yellow]")
        console.print(batch_prompt)
        console.print("[yellow]" + "═" * 80 + "[/yellow]\n")

        console.print("[bold yellow]Please validate the matches above.[/bold yellow]")
        console.print("[yellow]Provide your validation in JSON format:[/yellow]")
        console.print("""
{
  "batch_results": [
    {
      "product_index": 0,
      "product_key": "abc123",
      "product_name": "Product name",
      "product_url": "https://example.com/product",
      "validated_matches": [
        {
          "candidate_key": "xyz789",
          "candidate_name": "Candidate product name",
          "candidate_url": "https://example.com/candidate",
          "retailer": "HomePro",
          "is_match": true,
          "confidence": 0.85,
          "reasoning": "Same brand/model/dimensions. Use URL/retailer/model fields to verify."
        }
      ]
    }
  ]
}

NOTE: Use the URL, retailer, model, dimensions, material, and description fields
in your validation reasoning. These fields help verify if products are truly identical.
        """)

        # Save expected validation file path
        validation_file = f"apps/output/.claude_validations/batch_{batch_num+1:03d}.json"
        Path(validation_file).parent.mkdir(parents=True, exist_ok=True)

        console.print(f"\n[bold cyan]╔══════════════════════════════════════════════════════════════════╗[/bold cyan]")
        console.print(f"[bold cyan]║  Batch {batch_num + 1}/{total_batches} - Waiting for Claude Validation{' ' * 25}║[/bold cyan]")
        console.print(f"[bold cyan]╚══════════════════════════════════════════════════════════════════╝[/bold cyan]\n")

        console.print(f"[yellow]Batch prompt saved to:[/yellow]")
        console.print(f"  {prompt_file}\n")

        console.print(f"[yellow]Please validate in Claude Code chat, then save validation JSON to:[/yellow]")
        console.print(f"  {validation_file}\n")

        console.print(f"[dim]Expected JSON format:[/dim]")
        console.print("""[dim]{
  "batch_results": [
    {
      "product_index": 0,
      "product_key": "abc123",
      "validated_matches": [
        {
          "candidate_key": "xyz789",
          "is_match": true,
          "confidence": 0.85,
          "reasoning": "..."
        }
      ]
    }
  ]
}[/dim]
""")

        # Wait for validation file to be created
        console.print(f"[cyan]Waiting for validation file...[/cyan]")
        console.print(f"[dim]Press Ctrl+C to skip this batch[/dim]\n")

        import time
        validation = None

        try:
            while not Path(validation_file).exists():
                time.sleep(2)  # Check every 2 seconds

            # File exists, wait a moment for writing to complete
            time.sleep(1)

            # Read validation
            console.print(f"[green]✓ Validation file found![/green]")
            with open(validation_file, 'r', encoding='utf-8') as f:
                validation = json.load(f)

            batch_results = validation.get('batch_results', [])

            # Save results
            for result in batch_results:
                all_results.append(result)
                processed_indices.add(result['product_index'])

            # Save checkpoint
            checkpoint = {
                'processed_indices': list(processed_indices),
                'results': all_results
            }
            save_checkpoint(checkpoint)

            console.print(f"[green]✓ Batch {batch_num + 1} processed and saved[/green]")
            console.print(f"[green]  Progress: {len(processed_indices)}/{len(thai_products)} products[/green]\n")

        except KeyboardInterrupt:
            console.print("\n[yellow]Batch skipped by user[/yellow]\n")
            continue
        except json.JSONDecodeError as e:
            console.print(f"[red]✗ Invalid JSON: {e}[/red]")
            console.print("[yellow]Batch skipped. Fix and try again.[/yellow]\n")
            continue
        except Exception as e:
            console.print(f"[red]✗ Error reading validation: {e}[/red]")
            console.print("[yellow]Batch skipped.[/yellow]\n")
            continue

    # Save final results
    save_results(all_results)

    console.print("\n[bold green]═══════════════════════════════════════════════════[/bold green]")
    console.print("[bold green]  ✓ Matching Complete![/bold green]")
    console.print("[bold green]═══════════════════════════════════════════════════[/bold green]\n")

    # Summary
    table = Table(title="Summary")
    table.add_column("Metric", style="cyan")
    table.add_column("Value", style="green")

    table.add_row("Total Products", str(len(thai_products)))
    table.add_row("Processed", str(len(processed_indices)))
    table.add_row("Results Saved", str(len(all_results)))
    table.add_row("Output File", OUTPUT_FILE)

    console.print(table)

if __name__ == "__main__":
    main()
