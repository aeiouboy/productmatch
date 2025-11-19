#!/usr/bin/env python3
"""
Tier Distribution Analysis Script

Analyzes E2E workflow results to understand tier distribution and identify
opportunities for improving Tier 1 exact match performance.

Usage:
    python3 apps/analyze_tier_distribution.py --workflow-id ed19de05
    python3 apps/analyze_tier_distribution.py --latest
    python3 apps/analyze_tier_distribution.py --all

Created: 2025-11-19
Purpose: Support investigation of Tier 1 exact match zero matches issue (chore-f76fb15f)
"""

import json
import argparse
from pathlib import Path
from collections import Counter, defaultdict
from typing import Dict, List, Tuple
import sys

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent))

from exact_match_normalizer import (
    normalize_sku,
    normalize_barcode,
    normalize_model_exact,
    normalize_brand,
    create_composite_key
)


def load_workflow_results(workflow_id: str) -> Dict:
    """Load E2E workflow results from JSON file."""
    results_path = Path(f"apps/output/e2e_results/workflow_{workflow_id}_results.json")
    
    if not results_path.exists():
        raise FileNotFoundError(f"Workflow results not found: {results_path}")
    
    with open(results_path, 'r', encoding='utf-8') as f:
        return json.load(f)


def find_latest_workflow() -> str:
    """Find the latest workflow results file."""
    results_dir = Path("apps/output/e2e_results/")
    
    if not results_dir.exists():
        raise FileNotFoundError(f"Results directory not found: {results_dir}")
    
    workflow_files = list(results_dir.glob("workflow_*_results.json"))
    
    if not workflow_files:
        raise FileNotFoundError(f"No workflow results found in {results_dir}")
    
    # Sort by modification time, most recent first
    latest_file = max(workflow_files, key=lambda p: p.stat().st_mtime)
    
    # Extract workflow ID from filename
    workflow_id = latest_file.stem.replace("workflow_", "").replace("_results", "")
    
    return workflow_id


def analyze_tier_distribution(results: Dict) -> Dict:
    """Analyze tier distribution across all products."""
    tier_counts = Counter()
    total_products = len(results)
    
    for product_key, entry in results.items():
        tier = entry.get('matched_tier', 'unknown')
        tier_counts[tier] += 1
    
    # Calculate percentages
    tier_percentages = {}
    for tier, count in tier_counts.items():
        tier_percentages[tier] = (count / total_products) * 100
    
    return {
        'total_products': total_products,
        'tier_counts': dict(tier_counts),
        'tier_percentages': tier_percentages
    }


def analyze_potential_tier1_matches(results: Dict) -> List[Dict]:
    """
    Analyze products that could potentially match at Tier 1.
    
    Looks for products where source and top candidate share:
    - Same brand
    - Same model (or similar model)
    - Same SKU
    - Same barcode
    """
    potential_matches = []
    
    for product_key, entry in results.items():
        if entry.get('matched_tier') == 1:
            continue  # Already matched at Tier 1
        
        product = entry.get('product', {})
        candidates = entry.get('candidates', [])
        
        if not candidates:
            continue
        
        top_candidate = candidates[0]
        
        # Normalize fields
        src_sku = normalize_sku(product.get('sku', '') or '')
        src_barcode = normalize_barcode(product.get('barcode', '') or '')
        src_model = normalize_model_exact(product.get('model', '') or '')
        src_brand = normalize_brand(product.get('brand', '') or '')
        
        cand_sku = normalize_sku(top_candidate.get('sku', '') or '')
        cand_barcode = normalize_barcode(top_candidate.get('barcode', '') or '')
        cand_model = normalize_model_exact(top_candidate.get('model', '') or '')
        cand_brand = normalize_brand(top_candidate.get('brand', '') or '')
        
        # Check for potential matches
        match_reasons = []
        
        if src_sku and cand_sku and src_sku == cand_sku:
            match_reasons.append('sku')
        
        if src_barcode and cand_barcode and src_barcode == cand_barcode:
            match_reasons.append('barcode')
        
        if src_model and cand_model and src_model == cand_model:
            match_reasons.append('model')
        
        if src_brand and cand_brand and src_brand == cand_brand:
            if src_model and cand_model and src_model == cand_model:
                match_reasons.append('brand+model')
        
        if match_reasons:
            potential_matches.append({
                'product_key': product_key,
                'product_name': product.get('name', '')[:60] + '...',
                'candidate_name': top_candidate.get('name', '')[:60] + '...',
                'current_tier': entry.get('matched_tier'),
                'match_reasons': match_reasons,
                'src_sku': src_sku or 'N/A',
                'cand_sku': cand_sku or 'N/A',
                'src_brand': src_brand or 'N/A',
                'cand_brand': cand_brand or 'N/A',
                'src_model': src_model or 'N/A',
                'cand_model': cand_model or 'N/A',
            })
    
    return potential_matches


def analyze_field_availability(results: Dict) -> Dict:
    """Analyze which exact match fields are available in the data."""
    field_stats = defaultdict(lambda: {'present': 0, 'empty': 0})
    
    for product_key, entry in results.items():
        product = entry.get('product', {})
        
        for field in ['sku', 'product_code', 'barcode', 'model', 'brand']:
            value = product.get(field, '') or ''
            if value.strip():
                field_stats[field]['present'] += 1
            else:
                field_stats[field]['empty'] += 1
    
    total = len(results)
    
    # Calculate percentages
    for field, stats in field_stats.items():
        stats['coverage_percent'] = (stats['present'] / total) * 100
    
    return dict(field_stats)


def generate_report(
    workflow_id: str,
    tier_analysis: Dict,
    potential_matches: List[Dict],
    field_stats: Dict
) -> str:
    """Generate a formatted analysis report."""
    lines = []
    lines.append("=" * 80)
    lines.append(f"Tier Distribution Analysis Report")
    lines.append(f"Workflow ID: {workflow_id}")
    lines.append("=" * 80)
    lines.append("")
    
    # Tier Distribution
    lines.append("## Tier Distribution")
    lines.append("")
    lines.append(f"Total Products: {tier_analysis['total_products']}")
    lines.append("")
    
    for tier in sorted(tier_analysis['tier_counts'].keys()):
        count = tier_analysis['tier_counts'][tier]
        pct = tier_analysis['tier_percentages'][tier]
        lines.append(f"  Tier {tier}: {count:4d} ({pct:5.1f}%)")
    
    lines.append("")
    lines.append("Expected Distribution: Tier 1 (30%), Tier 2 (60%), Tier 3 (10%)")
    lines.append("")
    
    # Field Availability
    lines.append("## Field Availability")
    lines.append("")
    lines.append("Field coverage in source products:")
    lines.append("")
    
    for field, stats in sorted(field_stats.items()):
        lines.append(f"  {field:15s}: {stats['present']:4d} present, "
                    f"{stats['empty']:4d} empty ({stats['coverage_percent']:5.1f}% coverage)")
    
    lines.append("")
    
    # Potential Tier 1 Matches
    lines.append("## Potential Tier 1 Matches (Currently at Tier 2/3)")
    lines.append("")
    lines.append(f"Found {len(potential_matches)} products that could match at Tier 1")
    lines.append("")
    
    if potential_matches:
        lines.append("Examples:")
        lines.append("")
        
        for i, match in enumerate(potential_matches[:5]):
            lines.append(f"{i+1}. {match['product_name']}")
            lines.append(f"   Current Tier: {match['current_tier']}")
            lines.append(f"   Match Reasons: {', '.join(match['match_reasons'])}")
            lines.append(f"   Source SKU: {match['src_sku']}, Brand: {match['src_brand']}, Model: {match['src_model']}")
            lines.append(f"   Candidate SKU: {match['cand_sku']}, Brand: {match['cand_brand']}, Model: {match['cand_model']}")
            lines.append("")
        
        if len(potential_matches) > 5:
            lines.append(f"... and {len(potential_matches) - 5} more")
            lines.append("")
    
    # Recommendations
    lines.append("## Recommendations")
    lines.append("")
    
    tier1_pct = tier_analysis['tier_percentages'].get(1, 0)
    
    if tier1_pct < 10:
        lines.append("⚠️  CRITICAL: Tier 1 exact match is severely underperforming (< 10%)")
        lines.append("")
        lines.append("Possible causes:")
        lines.append("  1. Field-specific normalization not working correctly")
        lines.append("  2. Source and competitor products use different field names")
        lines.append("  3. Products lack populated exact match fields (check field coverage above)")
        lines.append("  4. Composite matching is not enabled or not working")
        lines.append("")
        lines.append("Actions:")
        lines.append("  1. Review field availability - if coverage is low, Tier 1 won't match")
        lines.append("  2. Enable composite matching in matching_config.py")
        lines.append("  3. Review data schema consistency across retailers")
        lines.append("  4. Consider adding more exact match fields (e.g., product_code)")
    elif tier1_pct < 20:
        lines.append("⚠️  WARNING: Tier 1 exact match is underperforming (< 20%)")
        lines.append("")
        lines.append("Consider enabling composite matching or adding more exact match fields.")
    elif tier1_pct > 50:
        lines.append("⚠️  WARNING: Tier 1 exact match may be too loose (> 50%)")
        lines.append("")
        lines.append("Review Tier 1 matches for false positives. Consider tightening criteria.")
    else:
        lines.append("✓ Tier 1 performance looks reasonable (20-50%)")
        lines.append("")
        lines.append("Continue monitoring and adjust thresholds as needed.")
    
    lines.append("")
    lines.append("=" * 80)
    
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(
        description="Analyze tier distribution in E2E workflow results"
    )
    parser.add_argument(
        '--workflow-id',
        help='Workflow ID to analyze (e.g., ed19de05)'
    )
    parser.add_argument(
        '--latest',
        action='store_true',
        help='Analyze the latest workflow results'
    )
    parser.add_argument(
        '--output',
        help='Output file path (default: apps/output/tier1_failure_analysis.md)'
    )
    
    args = parser.parse_args()
    
    # Determine workflow ID
    if args.latest:
        workflow_id = find_latest_workflow()
        print(f"Found latest workflow: {workflow_id}")
    elif args.workflow_id:
        workflow_id = args.workflow_id
    else:
        print("Error: Must specify either --workflow-id or --latest")
        return 1
    
    # Load results
    print(f"Loading workflow results: {workflow_id}")
    results = load_workflow_results(workflow_id)
    
    # Run analyses
    print("Analyzing tier distribution...")
    tier_analysis = analyze_tier_distribution(results)
    
    print("Analyzing potential Tier 1 matches...")
    potential_matches = analyze_potential_tier1_matches(results)
    
    print("Analyzing field availability...")
    field_stats = analyze_field_availability(results)
    
    # Generate report
    report = generate_report(workflow_id, tier_analysis, potential_matches, field_stats)
    
    # Output report
    if args.output:
        output_path = Path(args.output)
    else:
        output_path = Path("apps/output/tier1_failure_analysis.md")
    
    output_path.parent.mkdir(parents=True, exist_ok=True)
    
    with open(output_path, 'w', encoding='utf-8') as f:
        f.write(report)
    
    print(f"\nReport written to: {output_path}")
    print("\n" + report)
    
    return 0


if __name__ == '__main__':
    sys.exit(main())
