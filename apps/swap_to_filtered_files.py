#!/usr/bin/env python3
"""
Safely swap filtered product files to replace originals.

This script:
1. Validates that filtered files exist
2. Creates timestamped backups of originals
3. Renames filtered files to become the new defaults
4. Provides rollback instructions

Usage:
    python3 apps/swap_to_filtered_files.py --dry-run
    python3 apps/swap_to_filtered_files.py --apply
"""

import json
import shutil
from pathlib import Path
from datetime import datetime
import sys

# File mappings: original -> filtered
FILES_TO_SWAP = {
    'apps/product_master/thaiwatsadu_products.json': 'apps/product_master/thaiwatsadu_products_filtered.json',
    'apps/product_master/homepro_products.json': 'apps/product_master/homepro_products_filtered.json',
    'apps/product_master/ground_truth_master.json': 'apps/product_master/ground_truth_master_filtered.json',
}

# Backup suffix with timestamp
BACKUP_SUFFIX = f"_with_excluded_brands_{datetime.now().strftime('%Y%m%d_%H%M%S')}.backup"


def validate_files():
    """Validate that all required files exist"""
    print("\n" + "=" * 80)
    print("VALIDATING FILES")
    print("=" * 80)

    missing = []
    for original, filtered in FILES_TO_SWAP.items():
        original_path = Path(original)
        filtered_path = Path(filtered)

        print(f"\n{original_path.name}:")

        if not original_path.exists():
            print(f"  ⚠️  Original file NOT found: {original}")
            missing.append(original)
        else:
            print(f"  ✓ Original exists: {original}")

        if not filtered_path.exists():
            print(f"  ❌ Filtered file NOT found: {filtered}")
            missing.append(filtered)
        else:
            print(f"  ✓ Filtered exists: {filtered}")

    if missing:
        print(f"\n❌ Missing files: {len(missing)}")
        for f in missing:
            print(f"  - {f}")
        return False

    print(f"\n✓ All files validated successfully")
    return True


def show_file_stats():
    """Show statistics for original vs filtered files"""
    print("\n" + "=" * 80)
    print("FILE STATISTICS")
    print("=" * 80)

    for original, filtered in FILES_TO_SWAP.items():
        original_path = Path(original)
        filtered_path = Path(filtered)

        print(f"\n{original_path.name}:")

        with open(original_path, 'r', encoding='utf-8') as f:
            original_data = json.load(f)

        with open(filtered_path, 'r', encoding='utf-8') as f:
            filtered_data = json.load(f)

        original_count = len(original_data)
        filtered_count = len(filtered_data)
        diff = original_count - filtered_count
        diff_pct = (diff / original_count * 100) if original_count > 0 else 0

        print(f"  Original: {original_count:,} entries")
        print(f"  Filtered: {filtered_count:,} entries")
        print(f"  Removed:  {diff:,} entries ({diff_pct:.1f}%)")


def perform_swap(dry_run=True):
    """Perform the file swap"""
    print("\n" + "=" * 80)
    if dry_run:
        print("DRY RUN - PREVIEW OF CHANGES")
    else:
        print("PERFORMING FILE SWAP")
    print("=" * 80)

    for original, filtered in FILES_TO_SWAP.items():
        original_path = Path(original)
        filtered_path = Path(filtered)
        backup_path = Path(str(original_path).replace('.json', f'{BACKUP_SUFFIX}.json'))

        print(f"\n{original_path.name}:")
        print(f"  1. Backup: {original_path.name} → {backup_path.name}")
        print(f"  2. Rename: {filtered_path.name} → {original_path.name}")

        if not dry_run:
            # Create backup
            shutil.copy2(original_path, backup_path)
            print(f"     ✓ Backup created")

            # Remove original
            original_path.unlink()
            print(f"     ✓ Original removed")

            # Rename filtered to original
            filtered_path.rename(original_path)
            print(f"     ✓ Filtered file renamed")

    if dry_run:
        print("\n⚠️  This was a DRY RUN - no files were modified")
    else:
        print("\n✓ All files swapped successfully")


def show_rollback_instructions():
    """Show how to rollback if needed"""
    print("\n" + "=" * 80)
    print("ROLLBACK INSTRUCTIONS")
    print("=" * 80)
    print("\nIf you need to restore the original files with excluded brands:")
    print()

    for original, _ in FILES_TO_SWAP.items():
        original_path = Path(original)
        # Find the most recent backup
        backup_pattern = str(original_path).replace('.json', '_with_excluded_brands_*.backup.json')
        print(f"# Restore {original_path.name}")
        print(f"mv {backup_pattern} {original_path}")
        print()


def main():
    import argparse

    parser = argparse.ArgumentParser(description='Safely swap filtered product files')
    parser.add_argument('--dry-run', action='store_true', help='Preview changes without applying')
    parser.add_argument('--apply', action='store_true', help='Apply the file swap')

    args = parser.parse_args()

    if not args.dry_run and not args.apply:
        print("Please specify --dry-run or --apply")
        parser.print_help()
        return 1

    dry_run = args.dry_run

    # Step 1: Validate files exist
    if not validate_files():
        print("\n❌ Validation failed - cannot proceed")
        return 1

    # Step 2: Show statistics
    show_file_stats()

    # Step 3: Perform swap
    perform_swap(dry_run=dry_run)

    # Step 4: Show rollback instructions
    if not dry_run:
        show_rollback_instructions()

        print("\n" + "=" * 80)
        print("NEXT STEPS")
        print("=" * 80)
        print("\n✓ All scripts will now use the filtered files automatically:")
        print("  - adws/adw_e2e_auto_matcher.py")
        print("  - apps/matching_config.py")
        print("  - apps/database/product_ingestion.py")
        print("  - apps/database/batch_hybrid_matcher.py")
        print("\nYou can now run your matcher tests with the cleaned dataset!")
    else:
        print("\n" + "=" * 80)
        print("To apply these changes, run:")
        print("  python3 apps/swap_to_filtered_files.py --apply")
        print("=" * 80)

    return 0


if __name__ == '__main__':
    sys.exit(main())
