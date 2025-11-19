#!/usr/bin/env python3
"""
Automatically evaluate the latest workflow results.
This ensures we're always using the correct data.
"""

import json
import os
from pathlib import Path
from datetime import datetime
import sys

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent))


def find_latest_workflow():
    """Find the most recent workflow results."""
    e2e_dir = Path("apps/output/e2e_results")

    if not e2e_dir.exists():
        print("❌ No E2E results directory found")
        return None

    # Find all workflow results
    workflow_files = list(e2e_dir.glob("workflow_*_results.json"))

    if not workflow_files:
        print("❌ No workflow results found")
        return None

    # Sort by modification time (most recent first)
    workflow_files.sort(key=lambda p: p.stat().st_mtime, reverse=True)

    latest = workflow_files[0]
    workflow_id = latest.stem.replace('workflow_', '').replace('_results', '')

    # Get file age
    mtime = datetime.fromtimestamp(latest.stat().st_mtime)
    age = datetime.now() - mtime

    print(f"📂 Using latest workflow: {workflow_id}")
    if age.total_seconds() < 3600:
        print(f"   Created: {age.total_seconds()/60:.0f} minutes ago")
    else:
        print(f"   Created: {age.total_seconds()/3600:.1f} hours ago")

    return workflow_id, latest


def convert_to_auto_validated(workflow_id, workflow_file):
    """Convert workflow results to auto_validated.json format."""
    print(f"   Converting to auto_validated.json format...")

    with open(workflow_file, 'r') as f:
        results = json.load(f)

    # Convert to auto_validated format
    product_results_list = []
    for product_key, product_data in results.items():
        # Ensure all matches have the required fields
        auto_accepted = product_data.get('auto_accepted', [])
        for match in auto_accepted:
            match['is_match'] = True
            if 'candidate' in match and isinstance(match['candidate'], dict):
                match['candidate_key'] = match['candidate'].get('product_key', '')

        validated_matches = product_data.get('validated_matches', [])
        for match in validated_matches:
            if 'is_match' not in match:
                match['is_match'] = True
            if 'candidate' in match and isinstance(match['candidate'], dict):
                match['candidate_key'] = match['candidate'].get('product_key', '')

        product_results_list.append({
            'product_key': product_key,
            'product': product_data.get('product', {}),
            'auto_accepted': auto_accepted,
            'validated_matches': validated_matches,
            'auto_rejected': product_data.get('auto_rejected', []),
            'needs_review': product_data.get('needs_review', []),
        })

    # Create validation output
    validation_output = {
        'workflow_id': workflow_id,
        'timestamp': datetime.now().isoformat(),
        'processed_indices': list(range(len(product_results_list))),
        'batch_results': product_results_list,
        'stats': {
            'total_products': len(product_results_list),
            'auto_accepted': sum(len(p['auto_accepted']) for p in product_results_list),
            'validated_matches': sum(len(p['validated_matches']) for p in product_results_list),
        }
    }

    # Save as auto_validated.json
    auto_validated_path = Path("apps/output/.auto_validated.json")
    with open(auto_validated_path, 'w') as f:
        json.dump(validation_output, f, indent=2, ensure_ascii=False)

    print(f"   ✅ Saved {len(product_results_list)} products to auto_validated.json")
    print(f"      - {validation_output['stats']['auto_accepted']} auto-accepted matches")
    print(f"      - {validation_output['stats']['validated_matches']} validated matches")

    return auto_validated_path


def main():
    """Main evaluation flow."""
    print("=" * 70)
    print("  AUTOMATED WORKFLOW EVALUATION")
    print("=" * 70)
    print()

    # 1. Find latest workflow
    result = find_latest_workflow()
    if not result:
        return 1

    workflow_id, workflow_file = result

    # 2. Convert to auto_validated format
    auto_validated_path = convert_to_auto_validated(workflow_id, workflow_file)
    print()

    # 3. Run evaluation
    print("📊 Running evaluation...")
    print()

    try:
        from evaluate_e2e_results import evaluate_results
        evaluate_results(str(auto_validated_path))
    except ImportError as e:
        print(f"❌ Could not import evaluate_e2e_results: {e}")
        return 1

    # 4. Also run show_progress if available
    print()
    print("=" * 70)
    print("  RUNNING SHOW PROGRESS")
    print("=" * 70)

    os.system(f"python3 adws/adw_show_progress.py --file {workflow_file}")

    return 0


if __name__ == "__main__":
    sys.exit(main())