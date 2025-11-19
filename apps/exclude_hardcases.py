#!/usr/bin/env python3
"""
Exclude hardcase products from ground_truth_master.json.

Creates a backup before modifying the file.
"""

import json
from datetime import datetime
from pathlib import Path

PROJECT_ROOT = Path(__file__).parent.parent


def main():
    # Load hardcases
    hardcases_path = PROJECT_ROOT / "apps/product_master/hardcases.json"
    print(f"📂 Loading hardcases from: {hardcases_path}")

    with open(hardcases_path) as f:
        hardcase_urls = set(line.strip() for line in f if line.strip())

    print(f"   • Found {len(hardcase_urls)} hardcase URLs")

    # Load ground truth
    gt_path = PROJECT_ROOT / "apps/product_master/ground_truth_master.json"
    print(f"\n📂 Loading ground truth from: {gt_path}")

    with open(gt_path) as f:
        ground_truth = json.load(f)

    original_count = len(ground_truth)
    print(f"   • Original entries: {original_count}")

    # Create backup
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_path = PROJECT_ROOT / f"apps/product_master/ground_truth_master_with_hardcases_{timestamp}.backup.json"
    print(f"\n💾 Creating backup: {backup_path.name}")

    with open(backup_path, 'w', encoding='utf-8') as f:
        json.dump(ground_truth, f, ensure_ascii=False, indent=2)

    print(f"   ✓ Backup created successfully")

    # Filter out hardcases
    print(f"\n🔍 Filtering out hardcases...")

    filtered_ground_truth = []
    excluded_count = 0

    for entry in ground_truth:
        tw_url = entry.get("thaiwatsadu_url", "")
        if tw_url in hardcase_urls:
            excluded_count += 1
            print(f"   ✗ Excluding: {tw_url}")
        else:
            filtered_ground_truth.append(entry)

    print(f"\n📊 Summary:")
    print(f"   • Original entries: {original_count}")
    print(f"   • Excluded (hardcases): {excluded_count}")
    print(f"   • Remaining entries: {len(filtered_ground_truth)}")
    print(f"   • Reduction: {(excluded_count / original_count * 100):.1f}%")

    # Save filtered ground truth
    print(f"\n💾 Saving filtered ground truth to: {gt_path}")

    with open(gt_path, 'w', encoding='utf-8') as f:
        json.dump(filtered_ground_truth, f, ensure_ascii=False, indent=2)

    print(f"   ✓ Saved successfully")

    # Verify
    print(f"\n✅ Verification:")
    with open(gt_path) as f:
        verify_data = json.load(f)
    print(f"   • New file has {len(verify_data)} entries")
    print(f"   • Expected {len(filtered_ground_truth)} entries")

    if len(verify_data) == len(filtered_ground_truth):
        print(f"   ✓ Verification passed!")
    else:
        print(f"   ✗ Verification failed!")
        return 1

    print(f"\n🎯 COMPLETE!")
    print(f"\nBackup file: {backup_path}")
    print(f"Updated file: {gt_path}")

    return 0


if __name__ == "__main__":
    exit(main())
