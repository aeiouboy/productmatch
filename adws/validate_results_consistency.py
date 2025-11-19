#!/usr/bin/env python3
"""
Validate consistency between E2E matcher results and auto_validated.json.
Prevents using stale or mismatched validation files.
"""

import json
import os
from datetime import datetime, timedelta
from pathlib import Path
import hashlib


def get_file_hash(filepath):
    """Generate hash of file content for comparison."""
    if not os.path.exists(filepath):
        return None

    with open(filepath, 'rb') as f:
        return hashlib.md5(f.read()).hexdigest()[:8]


def check_results_consistency():
    """Check if auto_validated.json matches the latest workflow results."""

    issues = []
    warnings = []

    # 1. Check if auto_validated.json exists
    auto_validated_path = Path("apps/output/.auto_validated.json")
    if not auto_validated_path.exists():
        issues.append("❌ auto_validated.json does not exist")
        return issues, warnings

    # 2. Load auto_validated.json
    with open(auto_validated_path, 'r') as f:
        auto_validated = json.load(f)

    # 3. Check workflow ID
    workflow_id = auto_validated.get('workflow_id')
    if not workflow_id:
        issues.append("❌ auto_validated.json missing workflow_id")
    else:
        # Check if corresponding workflow results exist
        workflow_results_path = Path(f"apps/output/e2e_results/workflow_{workflow_id}_results.json")
        if not workflow_results_path.exists():
            issues.append(f"❌ Workflow results file not found: {workflow_results_path}")
        else:
            # Check timestamps
            av_timestamp = auto_validated.get('timestamp')
            if av_timestamp:
                try:
                    av_time = datetime.fromisoformat(av_timestamp)
                    now = datetime.now()
                    age = now - av_time

                    if age > timedelta(hours=24):
                        warnings.append(f"⚠️  auto_validated.json is {age.days} days old")
                    elif age > timedelta(hours=1):
                        warnings.append(f"⚠️  auto_validated.json is {age.total_seconds()/3600:.1f} hours old")
                except:
                    warnings.append("⚠️  Cannot parse timestamp in auto_validated.json")

    # 4. Check data consistency
    batch_results = auto_validated.get('batch_results', [])
    if not batch_results:
        issues.append("❌ auto_validated.json has no batch_results")
    else:
        # Count matches
        total_auto = sum(len(r.get('auto_accepted', [])) for r in batch_results)
        total_validated = sum(len(r.get('validated_matches', [])) for r in batch_results)

        # Check stats match
        stats = auto_validated.get('stats', {})
        if stats.get('auto_accepted', 0) != total_auto:
            issues.append(f"❌ Stats mismatch: claims {stats.get('auto_accepted', 0)} auto_accepted but found {total_auto}")

        if stats.get('validated_matches', 0) != total_validated:
            issues.append(f"❌ Stats mismatch: claims {stats.get('validated_matches', 0)} validated_matches but found {total_validated}")

    # 5. Find most recent workflow
    e2e_dir = Path("apps/output/e2e_results")
    if e2e_dir.exists():
        workflow_files = sorted(e2e_dir.glob("workflow_*_results.json"),
                              key=lambda p: p.stat().st_mtime, reverse=True)

        if workflow_files:
            latest_workflow = workflow_files[0]
            latest_id = latest_workflow.stem.replace('workflow_', '').replace('_results', '')

            if workflow_id != latest_id:
                warnings.append(f"⚠️  auto_validated.json is from workflow {workflow_id}")
                warnings.append(f"    but latest workflow is {latest_id}")
                warnings.append(f"    Latest: {latest_workflow.name}")

    # 6. Check for required fields in matches
    sample_size = min(3, len(batch_results))
    for i in range(sample_size):
        result = batch_results[i]
        all_matches = result.get('auto_accepted', []) + result.get('validated_matches', [])

        for match in all_matches:
            if 'is_match' not in match:
                issues.append(f"❌ Match missing 'is_match' field in product {i+1}")
                break
            if 'candidate_key' not in match and 'candidate' in match:
                warnings.append(f"⚠️  Match missing 'candidate_key' field in product {i+1}")
                break

    return issues, warnings


def create_validation_stamp(workflow_id, result_count, match_count):
    """Create a validation stamp for tracking."""
    stamp = {
        'workflow_id': workflow_id,
        'timestamp': datetime.now().isoformat(),
        'result_count': result_count,
        'match_count': match_count,
        'file_hash': get_file_hash(f"apps/output/e2e_results/workflow_{workflow_id}_results.json")
    }

    stamp_file = Path("apps/output/.validation_stamp.json")
    with open(stamp_file, 'w') as f:
        json.dump(stamp, f, indent=2)

    return stamp


def main():
    """Run consistency check and report issues."""
    print("🔍 Checking results consistency...")
    print()

    issues, warnings = check_results_consistency()

    if issues:
        print("❌ CRITICAL ISSUES FOUND:")
        for issue in issues:
            print(f"   {issue}")
        print()
        print("🔧 TO FIX:")
        print("   1. Run: ./adws/adw_e2e_auto_matcher.py --max-products 50")
        print("   2. Wait for completion")
        print("   3. The script will automatically update auto_validated.json")
        print()

    if warnings:
        print("⚠️  WARNINGS:")
        for warning in warnings:
            print(f"   {warning}")
        print()

    if not issues and not warnings:
        print("✅ All validation files are consistent!")

        # Show current status
        with open("apps/output/.auto_validated.json", 'r') as f:
            data = json.load(f)

        print()
        print(f"📊 Current validation status:")
        print(f"   Workflow ID: {data.get('workflow_id', 'unknown')}")
        print(f"   Products: {len(data.get('batch_results', []))}")

        stats = data.get('stats', {})
        print(f"   Auto-accepted: {stats.get('auto_accepted', 0)}")
        print(f"   Validated: {stats.get('validated_matches', 0)}")

        # Calculate freshness
        if data.get('timestamp'):
            try:
                ts = datetime.fromisoformat(data['timestamp'])
                age = datetime.now() - ts
                if age.total_seconds() < 3600:
                    print(f"   Age: {age.total_seconds()/60:.0f} minutes")
                else:
                    print(f"   Age: {age.total_seconds()/3600:.1f} hours")
            except:
                pass

    return len(issues) == 0


if __name__ == "__main__":
    import sys
    success = main()
    sys.exit(0 if success else 1)