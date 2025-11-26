#!/usr/bin/env python3
"""
# /// script
# requires-python = ">=3.11"
# dependencies = [
#   "rich>=13.0.0",
#   "supabase>=2.0.0",
#   "python-dotenv>=1.0.0",
# ]
# ///

ADW: Show Claude Validation Progress

Displays a summary of auto-validated product matching results and compares them
against ground truth to show accuracy metrics (precision, recall, F1-score).

USAGE:
  1. First run auto-validation: uv run adws/adw_auto_validate.py
  2. Then view progress: uv run adws/adw_show_progress.py

This script PREFERS apps/output/e2e_results/workflow_*_results.json (complete product data)
and falls back to apps/output/.auto_validated.json only if no E2E results exist.
Compares results against ground truth using URL-based matching.

Note: Uses hash-based and URL-based matching. Ground truth master file contains direct
Thai Watsadu → HomePro mappings with both hash keys and URLs. Batch fetches URLs for
both Thai Watsadu products AND HomePro candidates to enable accurate matching.
"""

import json
from pathlib import Path
from rich.console import Console
from rich.table import Table

console = Console()

# Fallback file if no E2E workflow results exist
RESULTS_FILE = "apps/output/.auto_validated.json"
GROUND_TRUTH_FILE = "apps/test_awnser/ground_truth_cleaned.json"  # Full ground truth with all retailers

def load_checkpoint():
    """Load validation results - ALWAYS prefers E2E workflow results when available.

    Returns dict with 'processed_indices' and 'results' keys.
    Priority (strictly enforced):
    1. Latest E2E workflow results file (apps/output/e2e_results/workflow_*_results.json)
       - Contains complete product data including URLs for ground truth lookup
    2. Fallback to .auto_validated.json ONLY if no E2E workflow files exist
       - Has minimal format without URLs, requires Supabase fallback
    """
    # First, try to find the best E2E workflow results
    # Priority: Most recent workflow from today, otherwise largest from last 24 hours
    import time
    e2e_results_dir = Path("apps/output/e2e_results")
    if e2e_results_dir.exists():
        # Find all workflow result files
        workflow_files = list(e2e_results_dir.glob("workflow_*_results.json"))
        if workflow_files:
            # Filter to files from last 24 hours
            now = time.time()
            recent_files = [f for f in workflow_files if (now - f.stat().st_mtime) < 86400]

            if recent_files:
                # Use the most recent file (by modification time) from last 24 hours
                selected_workflow = max(recent_files, key=lambda p: p.stat().st_mtime)
                console.print(f"[cyan]📂 Loading most recent E2E workflow from last 24h: {selected_workflow.name}[/cyan]")
            else:
                # No recent files, use most recent overall
                selected_workflow = max(workflow_files, key=lambda p: p.stat().st_mtime)
                console.print(f"[cyan]📂 Loading most recent E2E workflow: {selected_workflow.name}[/cyan]")

            # Load the file to check product count
            try:
                with open(selected_workflow, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    product_count = len(data) if isinstance(data, dict) else len(data.get('batch_results', []))
                console.print(f"[dim]   ({product_count} products)[/dim]")
                results_path = selected_workflow
            except Exception as e:
                console.print(f"[red]✗ Error reading workflow file {selected_workflow.name}: {e}[/red]")
                console.print(f"[yellow]⚠ This workflow file exists but cannot be read. Please check the file.[/yellow]")
                # DO NOT fall back to RESULTS_FILE - we want to see the error
                results_path = selected_workflow
        else:
            # No E2E workflow files, use default
            results_path = Path(RESULTS_FILE)
    else:
        results_path = Path(RESULTS_FILE)

    if not results_path.exists():
        console.print(f"[yellow]Results file not found: {results_path}[/yellow]")
        console.print("[cyan]Run one of these commands first to generate validation results:[/cyan]")
        console.print("  • ./adws/adw_e2e_auto_matcher.py --max-products 100")
        console.print("  • uv run adws/adw_auto_validate.py")
        return {'processed_indices': [], 'results': []}

    try:
        with open(results_path, 'r', encoding='utf-8') as f:
            data = json.load(f)

            # Handle both formats:
            # 1. Dict format from E2E matcher: {product_key: {product, auto_accepted, ...}}
            # 2. List format from auto-validator: {batch_results: [...]}
            if isinstance(data, dict):
                # Check if it's E2E format (dict with product_keys as keys)
                if 'batch_results' in data:
                    # Auto-validator format
                    results_list = data.get('batch_results', [])
                else:
                    # E2E matcher format - convert dict to list
                    results_list = []
                    for product_key, product_data in data.items():
                        # Add product_key to the data
                        product_data['product_key'] = product_key
                        results_list.append(product_data)
            else:
                # Already a list
                results_list = data

            return {
                'processed_indices': list(range(len(results_list))),
                'results': results_list
            }
    except json.JSONDecodeError as e:
        console.print(f"[red]Error reading results file: {e}[/red]")
        return {'processed_indices': [], 'results': []}

def load_ground_truth():
    """Load ground truth data."""
    gt_path = Path(GROUND_TRUTH_FILE)
    if gt_path.exists():
        with open(gt_path, 'r', encoding='utf-8') as f:
            return json.load(f)
    return []

def build_ground_truth_lookup(ground_truth):
    """
    Build dual lookup dicts: hash_lookup and url_lookup for Thai Watsadu products.

    Ground truth cleaned has flat structure where all products from all retailers are
    listed, grouped by product_key (product name). Each entry contains: {url, product_key,
    retailer, product_name, brand, sku, category, price, ...}.

    Returns two dicts (hash_lookup, url_lookup), each mapping to:
    - has_match: bool (True if product has matches from other retailers)
    - expected_urls: set of competitor URLs (URLs from all retailers except ThaiWatsadu)
    - expected_hash_keys: set of competitor hash keys (extracted from URLs)
    - tw_url: Thai Watsadu URL
    - retailer_matches: dict of {retailer: [urls]} for all matching retailers

    The dual lookup strategy provides:
    1. hash_lookup: Fast lookup by product_key (hash from thaiwatsadu_products.json)
    2. url_lookup: Lookup by thaiwatsadu_url
    """
    from collections import defaultdict

    # First, group all entries by product_key (product name)
    match_groups = defaultdict(list)
    for entry in ground_truth:
        match_groups[entry['product_key']].append(entry)

    hash_lookup = {}
    url_lookup = {}

    # Process each match group
    for product_key, entries in match_groups.items():
        # Find ThaiWatsadu entries
        tw_entries = [e for e in entries if e['retailer'] == 'ThaiWatsadu']

        # Find competitor entries (all non-ThaiWatsadu retailers)
        competitor_entries = [e for e in entries if e['retailer'] != 'ThaiWatsadu']

        # Process each ThaiWatsadu product
        for tw_entry in tw_entries:
            tw_url = tw_entry.get('url', '')
            tw_hash_key = tw_entry.get('product_key', '')  # Note: In thaiwatsadu_products.json, this is a hash

            if not tw_url:
                continue

            # Build expected URLs and hash keys from competitors
            expected_urls = set()
            expected_hash_keys = set()
            retailer_matches = defaultdict(list)

            for comp_entry in competitor_entries:
                comp_url = comp_entry.get('url', '')
                comp_retailer = comp_entry.get('retailer', '')

                if comp_url:
                    expected_urls.add(comp_url)
                    retailer_matches[comp_retailer].append(comp_url)

                    # Try to extract hash key from URL (if product is from master files)
                    # Hash keys are typically the last part of URLs or in product_key field
                    comp_hash = comp_entry.get('product_key', '')
                    if comp_hash:
                        expected_hash_keys.add(comp_hash)

            # Build lookup data
            lookup_data = {
                'has_match': len(competitor_entries) > 0,
                'expected_urls': expected_urls,
                'expected_hash_keys': expected_hash_keys,
                'tw_url': tw_url,
                'retailer_matches': dict(retailer_matches)
            }

            # Store in URL lookup (always available)
            url_lookup[tw_url] = lookup_data

            # Also store by hash key if available (from thaiwatsadu_products.json during runtime)
            # This will be populated when we load the actual products
            if tw_hash_key:
                hash_lookup[tw_hash_key] = lookup_data

    return hash_lookup, url_lookup

def main():
    checkpoint = load_checkpoint()
    results = checkpoint.get('results', [])
    processed = checkpoint.get('processed_indices', [])

    if not results:
        console.print("[yellow]No results yet. Start validation first.[/yellow]")
        return

    # Load ground truth
    ground_truth = load_ground_truth()
    hash_lookup, url_lookup = build_ground_truth_lookup(ground_truth)

    # Also load validation_batches.json to get products with NO candidates
    console.print("[cyan]Loading validation batches to include products with no candidates...[/cyan]")
    validation_batches_file = Path("apps/output/validation_batches.json")
    products_without_candidates = []

    if validation_batches_file.exists():
        with open(validation_batches_file, 'r', encoding='utf-8') as f:
            all_batches = json.load(f)
            # Find products with no candidates
            products_without_candidates = [
                b['product'] for b in all_batches
                if not b.get('candidates')
            ]
            console.print(f"[cyan]Found {len(products_without_candidates)} products with no candidates[/cyan]")

    # OPTIMIZED: Extract URLs directly from results file first (bypasses Supabase dependency)
    console.print("[cyan]Extracting product URLs from results file...[/cyan]")

    product_url_map = {}

    # Extract URLs from the results themselves
    # Handle both dict format (raw E2E) and list format (converted by load_checkpoint)
    if isinstance(results, dict):
        results_iter = results.items()
    else:
        results_iter = [(r.get('product_key', ''), r) for r in results]

    for product_key, r in results_iter:
        # Try to get product URL from nested 'product' key (E2E format)
        product_data = r.get('product', {})
        product_url = product_data.get('url', '')

        # Fallback: try direct URL key (batch validator format)
        if not product_url:
            product_url = r.get('url', '')

        if product_key and product_url:
            product_url_map[product_key] = product_url

        # Extract candidate URLs from auto_accepted and validated_matches
        auto_accepted = r.get('auto_accepted', [])
        validated_matches = r.get('validated_matches', [])
        all_matches = auto_accepted + validated_matches

        for match in all_matches:
            candidate = match.get('candidate', match)
            candidate_key = candidate.get('product_key', '')
            candidate_url = candidate.get('url', '')
            if candidate_key and candidate_url:
                product_url_map[candidate_key] = candidate_url

    # Add products without candidates to the map
    for product_data in products_without_candidates:
        product_key = product_data.get('product_key', '')
        product_url = product_data.get('url', '')
        if product_key and product_url:
            product_url_map[product_key] = product_url

    console.print(f"[green]✓ Extracted {len(product_url_map)} product URLs from results[/green]")

    # FALLBACK: If URLs are missing, try Supabase batch fetch (for old result files)
    missing_product_keys = []

    # Handle both dict format (E2E) and list format (batch validator)
    if isinstance(results, dict):
        # E2E format: {product_key: {...}}
        for product_key in results.keys():
            if product_key not in product_url_map:
                missing_product_keys.append(product_key)
    else:
        # Batch validator format: [{product_key: ..., ...}, ...]
        for r in results:
            product_key = r.get('product_key', '')
            if product_key and product_key not in product_url_map:
                missing_product_keys.append(product_key)

    if missing_product_keys:
        console.print(f"[yellow]⚠ {len(missing_product_keys)} products missing URLs, fetching from Supabase...[/yellow]")

        import sys
        sys.path.insert(0, str(Path(__file__).parent.parent))
        sys.path.insert(0, str(Path(__file__).parent.parent / "apps" / "database"))
        from supabase_client import SupabaseClient

        db_client = SupabaseClient()

        # Batch fetch missing keys
        BATCH_SIZE = 500
        total_batches = (len(missing_product_keys) + BATCH_SIZE - 1) // BATCH_SIZE

        for i in range(0, len(missing_product_keys), BATCH_SIZE):
            batch = missing_product_keys[i:i + BATCH_SIZE]
            batch_num = i // BATCH_SIZE + 1
            console.print(f"[dim]  Fetching batch {batch_num}/{total_batches} ({len(batch)} keys)...[/dim]")

            response = db_client.client.table('products').select('product_key,url').in_('product_key', batch).execute()
            for product in response.data:
                product_url_map[product['product_key']] = product.get('url', '')

        console.print(f"[green]✓ Total {len(product_url_map)} product URLs loaded[/green]\n")
    else:
        console.print(f"[green]✓ All URLs extracted from results (Supabase not needed)[/green]\n")

    # Classify results (including products with no candidates)
    total_products_validated = len(results)
    total_products_no_candidates = len(products_without_candidates)
    total_products_in_test = total_products_validated + total_products_no_candidates

    # True positives: Found match and ground truth has competitor matches
    # False positives: Found match but ground truth has NO competitor matches
    # True negatives: No match and ground truth has NO competitor matches (CORRECT!)
    # False negatives: No match but ground truth HAS competitor matches (MISSED!)

    true_positives = 0  # Correct matches
    false_positives = 0  # Wrong matches (shouldn't exist)
    true_negatives = 0  # Correct no-match (no competitor matches in ground truth)
    false_negatives = 0  # Missed matches (should have found but didn't)

    total_matches_found = 0
    unknown_products = 0  # Not in ground truth

    # Track wrong matches for display (matched but URLs don't match ground truth)
    wrong_matches_list = []

    # Process validated results
    for result in results:
        product_key = result.get('product_key', '')
        # IMPORTANT: Include BOTH auto_accepted AND validated_matches
        auto_accepted = result.get('auto_accepted', [])
        validated_matches = result.get('validated_matches', [])
        validated = auto_accepted + validated_matches

        # Get product URL from batch-fetched map
        product_url = product_url_map.get(product_key, '')

        # Try to find in ground truth by hash key first, then URL fallback
        gt_info_by_hash = hash_lookup.get(product_key)
        gt_info_by_url = url_lookup.get(product_url) if product_url else None
        gt_info = gt_info_by_hash or gt_info_by_url

        if gt_info is None:
            # Product not in ground truth - add diagnostic output
            # Uncomment for debugging:
            # console.print(f"[dim]  ℹ Ground truth lookup failed for {product_key[:12]}...[/dim]")
            # console.print(f"[dim]    - Hash lookup: {'Found' if gt_info_by_hash else 'Not found'}[/dim]")
            # console.print(f"[dim]    - URL: {product_url[:50] if product_url else 'No URL available'}[/dim]")
            # console.print(f"[dim]    - URL lookup: {'Found' if gt_info_by_url else 'Not found'}[/dim]")
            unknown_products += 1
            if validated:
                total_matches_found += len(validated)
            continue

        # Only count matches where is_match is True
        positive_matches = [m for m in validated if m.get('is_match', True)]
        has_match = len(positive_matches) > 0
        should_have_match = gt_info['has_match']
        expected_urls = gt_info.get('expected_urls', set())
        expected_hash_keys = gt_info.get('expected_hash_keys', set())  # Get expected hash keys

        if has_match and should_have_match:
            # We found matches, and ground truth says there should be matches
            # But check if we matched the CORRECT products (by URL or hash key)
            correct_match_count = 0
            wrong_match_items = []

            for match in positive_matches:
                # Get candidate data - auto_accepted has 'candidate' wrapper, validated_matches might not
                candidate = match.get('candidate', match)

                # Extract candidate URL and hash key
                candidate_url = ''
                candidate_hash_key = ''

                if 'product' in candidate:
                    candidate_url = candidate['product'].get('url', '')
                    candidate_hash_key = candidate['product'].get('product_key', '')
                else:
                    candidate_url = candidate.get('url', '')
                    candidate_hash_key = candidate.get('product_key', '')

                # Fallback: try product_key lookup if still no URL
                if not candidate_url and candidate_hash_key:
                    candidate_url = product_url_map.get(candidate_hash_key, '')

                # Normalize URL - remove query params and fragments for comparison
                candidate_url_clean = candidate_url.split('?')[0].split('#')[0] if candidate_url else ''
                expected_urls_clean = {url.split('?')[0].split('#')[0] for url in expected_urls}

                # FIX: Check BOTH URL and hash key
                # A match is correct if either the URL matches OR the hash key matches
                url_matches = candidate_url_clean in expected_urls_clean if candidate_url_clean else False
                hash_matches = candidate_hash_key in expected_hash_keys if candidate_hash_key else False

                if url_matches or hash_matches:
                    correct_match_count += 1
                else:
                    # Wrong match - neither URL nor hash key matches ground truth
                    wrong_match_items.append(match)

            # Count correct matches (each correct match is a true positive)
            true_positives += correct_match_count

            # If we found at least one correct match but also wrong ones, still count the wrong ones
            if wrong_match_items:
                false_positives += len(wrong_match_items)
                wrong_matches_list.append({
                    'product_key': product_key,
                    'matches': wrong_match_items
                })

            # If we didn't find ANY correct match despite having matches, it's a missed match
            if correct_match_count == 0:
                false_negatives += 1

            total_matches_found += len(positive_matches)

        elif has_match and not should_have_match:
            # Matched but ground truth has NO competitor matches at all
            false_positives += len(positive_matches)
            total_matches_found += len(positive_matches)
            # Track all as wrong matches
            wrong_matches_list.append({
                'product_key': product_key,
                'matches': positive_matches
            })
        elif not has_match and should_have_match:
            false_negatives += 1
        elif not has_match and not should_have_match:
            true_negatives += 1

    # Process products with NO candidates (they're all "no match" decisions)
    no_candidates_missed = 0
    no_candidates_correct = 0

    for product_data in products_without_candidates:
        product_key = product_data.get('product_key', '')
        product_url = product_url_map.get(product_key, '')

        # Try to find in ground truth by hash key first, then URL fallback
        gt_info_by_hash = hash_lookup.get(product_key)
        gt_info_by_url = url_lookup.get(product_url) if product_url else None
        gt_info = gt_info_by_hash or gt_info_by_url

        if gt_info is None:
            # Product not in ground truth - same diagnostic pattern as above
            # Uncomment for debugging:
            # console.print(f"[dim]  ℹ Ground truth lookup failed for {product_key[:12]}... (no candidates)[/dim]")
            # console.print(f"[dim]    - Hash lookup: {'Found' if gt_info_by_hash else 'Not found'}[/dim]")
            # console.print(f"[dim]    - URL: {product_url[:50] if product_url else 'No URL available'}[/dim]")
            # console.print(f"[dim]    - URL lookup: {'Found' if gt_info_by_url else 'Not found'}[/dim]")
            unknown_products += 1
            continue

        should_have_match = gt_info['has_match']

        # No candidates = no match
        if should_have_match:
            false_negatives += 1  # Missed (should have found but no candidates)
            no_candidates_missed += 1
        else:
            true_negatives += 1  # Correct no-match
            no_candidates_correct += 1

    # Display simple summary
    console.print("\n[bold cyan]═══════════════════════════════════════════════════[/bold cyan]")
    console.print("[bold cyan]  Claude Validation Progress[/bold cyan]")
    console.print("[bold cyan]═══════════════════════════════════════════════════[/bold cyan]\n")

    # Calculate breakdown of missed matches
    missed_with_candidates = false_negatives - no_candidates_missed

    # Summary header
    console.print(f"[bold white]Total Test Size:[/bold white] {total_products_in_test} products")
    console.print(f"  • Products with candidates (validated): {total_products_validated}")
    console.print(f"  • Products with NO candidates (auto-classified): {total_products_no_candidates}")
    console.print(f"    └─ Correct No-Match: [green]{no_candidates_correct}[/green] | Missed Match: [red]{no_candidates_missed}[/red] (only from no candidates)")
    console.print()

    # Show breakdown of missed matches (total from table)
    console.print(f"[bold yellow]Total Missed Matches Breakdown:[/bold yellow]")
    console.print(f"  • From products WITH candidates: [red]{missed_with_candidates}[/red] (had candidates but didn't match)")
    console.print(f"  • From products with NO candidates: [red]{no_candidates_missed}[/red] (no candidates found)")
    console.print(f"  • [bold red]Total Missed (in table below): {false_negatives}[/bold red]")
    console.print()

    # SUMMARY: Show actual match counts first
    total_auto_accepted = sum(len(r.get('auto_accepted', [])) for r in results)
    total_validated = sum(len(r.get('validated_matches', [])) for r in results)
    total_all_matches = total_auto_accepted + total_validated
    products_with_matches = sum(1 for r in results if r.get('auto_accepted') or r.get('validated_matches'))

    console.print("[bold]📊 Match Summary:[/bold]")
    console.print(f"  [green]✓[/green] Products with matches found: [bold]{products_with_matches}/{len(results)}[/bold]")
    console.print(f"  [green]✓[/green] Total matches: [bold]{total_all_matches}[/bold] (auto-accepted: {total_auto_accepted}, LLM-validated: {total_validated})")
    console.print()

    table = Table(show_header=True, header_style="bold magenta", title=f"Ground Truth Comparison (All {total_products_in_test} Products)")
    table.add_column("Result Type", style="cyan", width=35)
    table.add_column("Count", justify="right", style="white", width=10)
    table.add_column("Meaning", style="dim", width=40)

    table.add_row(
        "[bold green]✓ Correct Matches[/bold green]",
        f"[green]{true_positives}[/green]",
        "Found match (ground truth has matches)"
    )
    table.add_row(
        "[bold green]✓ Correct No-Match[/bold green]",
        f"[green]{true_negatives}[/green]",
        "No match (ground truth has NO matches)"
    )
    table.add_row(
        "[bold red]✗ Wrong Matches[/bold red]",
        f"[red]{false_positives}[/red]",
        "Found match (ground truth has NO matches)"
    )
    table.add_row(
        "[bold red]✗ Missed Matches[/bold red]",
        f"[red]{false_negatives}[/red]",
        "No match (ground truth HAS matches)"
    )

    if unknown_products > 0:
        table.add_row(
            "[yellow]? Unknown Products[/yellow]",
            f"[yellow]{unknown_products}[/yellow]",
            "Not in ground truth"
        )

    console.print(table)
    console.print()

    # Calculate metrics
    total_known = total_products_in_test - unknown_products
    accuracy = ((true_positives + true_negatives) / total_known * 100) if total_known > 0 else 0
    precision = (true_positives / (true_positives + false_positives) * 100) if (true_positives + false_positives) > 0 else 0
    recall = (true_positives / (true_positives + false_negatives) * 100) if (true_positives + false_negatives) > 0 else 0
    f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) > 0 else 0

    console.print(f"[bold cyan]Metrics:[/bold cyan]")
    console.print(f"  Accuracy:  [bold]{accuracy:.1f}%[/bold] (correct decisions / total)")
    console.print(f"  Precision: [bold]{precision:.1f}%[/bold] (correct matches / all matches found)")
    console.print(f"  Recall:    [bold]{recall:.1f}%[/bold] (correct matches / all expected matches)")
    console.print(f"  F1-Score:  [bold]{f1:.1f}%[/bold] (balance of precision & recall)")
    console.print()

    # ADDITIONAL: Show raw match counts from results file
    total_auto_accepted = sum(len(r.get('auto_accepted', [])) for r in results)
    total_validated = sum(len(r.get('validated_matches', [])) for r in results)
    total_matches_in_results = total_auto_accepted + total_validated

    console.print("[bold cyan]Raw Match Counts from Results:[/bold cyan]")
    console.print(f"  • Auto-accepted matches: {total_auto_accepted}")
    console.print(f"  • LLM-validated matches: {total_validated}")
    console.print(f"  • Total matches found: {total_matches_in_results}")
    console.print(f"  • Products with matches: {sum(1 for r in results if r.get('auto_accepted') or r.get('validated_matches'))}/{len(results)}")
    console.print()

    # Show recent matches
    recent_with_matches = [r for r in results[-10:] if r.get('validated_matches') or r.get('auto_accepted')]

    if recent_with_matches:
        console.print("[bold cyan]Recent Matches (last 10 products):[/bold cyan]\n")

        for result in recent_with_matches:
            product_key = result.get('product_key', 'Unknown')
            auto_accepted = result.get('auto_accepted', [])
            validated_matches = result.get('validated_matches', [])
            matches = auto_accepted + validated_matches

            console.print(f"  [cyan]Product:[/cyan] {product_key[:12]}...")
            for match in matches:
                # Extract candidate key from nested structure
                candidate_obj = match.get('candidate', {})
                if isinstance(candidate_obj, dict):
                    # Try to get product_key from candidate.product or candidate directly
                    candidate_product = candidate_obj.get('product', candidate_obj)
                    candidate_key = candidate_product.get('product_key', 'Unknown')
                    candidate_name = candidate_product.get('name', 'Unknown')[:40]
                else:
                    candidate_key = 'Unknown'
                    candidate_name = 'Unknown'

                confidence = match.get('confidence', 0.0)
                # Auto-accepted uses 'reason', validated uses 'reasoning'
                reasoning = match.get('reasoning', match.get('reason', 'No reason'))

                console.print(f"    → [green]Match:[/green] {candidate_name}... "
                            f"([bold]{confidence:.0%}[/bold])")
                console.print(f"      [dim]{reasoning[:80]}...[/dim]")
            console.print()

    # Show wrong matches (always show, even if 0)
    console.print(f"[bold red]Wrong Matches ({len(wrong_matches_list)} products):[/bold red]")
    if len(wrong_matches_list) == 0:
        console.print("  [green]No wrong matches found! All matches align with ground truth.[/green]\n")
    else:
        console.print(f"  [yellow]Found {len(wrong_matches_list)} products with wrong matches (URLs don't match ground truth)[/yellow]\n")
        # Show first 10 wrong matches
        for item in wrong_matches_list[:10]:
            product_key = item.get('product_key', 'Unknown')
            matches = item.get('matches', [])

            console.print(f"  [cyan]Product:[/cyan] {product_key[:12]}...")
            for match in matches:
                # Extract candidate key from nested structure (same as above)
                candidate_obj = match.get('candidate', {})
                if isinstance(candidate_obj, dict):
                    candidate_product = candidate_obj.get('product', candidate_obj)
                    candidate_key = candidate_product.get('product_key', 'Unknown')
                    candidate_name = candidate_product.get('name', 'Unknown')[:40]
                else:
                    candidate_key = 'Unknown'
                    candidate_name = 'Unknown'

                confidence = match.get('confidence', 0.0)
                reasoning = match.get('reasoning', match.get('reason', 'No reason'))

                console.print(f"    → [red]Wrong Match:[/red] {candidate_name}... "
                            f"([bold]{confidence:.0%}[/bold])")
                console.print(f"      [dim]{reasoning[:80]}...[/dim]")
            console.print()

    console.print(f"[dim]Results file: {RESULTS_FILE}[/dim]\n")

if __name__ == "__main__":
    main()
