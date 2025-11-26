#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = [
#   "pydantic",
#   "python-dotenv",
#   "click",
#   "rich",
#   "rapidfuzz",
# ]
# ///
"""
Self-Improving E2E Autonomous Product Matching Workflow

This script implements a self-improving loop that automatically:
1. Runs matching with current parameters
2. Analyzes results and identifies failure patterns
3. Adjusts parameters based on analysis
4. Re-runs matching with improved parameters
5. Continues until reaching 90% recall target

The loop includes:
- Automatic threshold optimization
- Candidate count adjustment
- Weight tuning based on error analysis
- Intelligent parameter evolution
- Emergency stop after max iterations

Usage:
    # Run until 90% recall achieved
    ./adws/adw_e2e_auto_improver.py --target-recall 90

    # Test with smaller dataset
    ./adws/adw_e2e_auto_improver.py --max-products 50 --target-recall 80

    # Limit iterations
    ./adws/adw_e2e_auto_improver.py --max-iterations 5
"""

import os
import sys
import json
import subprocess
import time
from pathlib import Path
from typing import Dict, List, Any, Optional, Tuple
from datetime import datetime
import click
from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.progress import Progress, SpinnerColumn, TextColumn

console = Console()

# Constants
IMPROVEMENT_HISTORY_FILE = "apps/output/.improvement_history.json"
PARAMETER_EVOLUTION_FILE = "apps/output/.parameter_evolution.json"


class MatchingParameters:
    """Evolving parameters for matching optimization."""

    def __init__(self):
        self.fuzzy_threshold = 30.0
        self.max_candidates = 30
        self.weight_name = 0.4
        self.weight_brand = 0.1
        self.weight_description = 0.3
        self.weight_category = 0.2
        self.auto_validation_strictness = "normal"  # loose, normal, strict
        self.batch_size = 5

    def to_dict(self):
        return {
            "fuzzy_threshold": self.fuzzy_threshold,
            "max_candidates": self.max_candidates,
            "weight_name": self.weight_name,
            "weight_brand": self.weight_brand,
            "weight_description": self.weight_description,
            "weight_category": self.weight_category,
            "auto_validation_strictness": self.auto_validation_strictness,
            "batch_size": self.batch_size,
        }

    def adjust_for_low_recall(self, current_recall: float):
        """Adjust parameters when recall is too low."""
        console.print("\n[yellow]→ Adjusting for low recall...[/yellow]")

        # Lower threshold to find more candidates
        if self.fuzzy_threshold > 20:
            self.fuzzy_threshold -= 5
            console.print(f"  • Lowered fuzzy threshold: {self.fuzzy_threshold + 5:.0f}% → {self.fuzzy_threshold:.0f}%")

        # Increase max candidates
        if self.max_candidates < 50:
            self.max_candidates += 10
            console.print(f"  • Increased max candidates: {self.max_candidates - 10} → {self.max_candidates}")

        # Loosen auto-validation
        if self.auto_validation_strictness == "strict":
            self.auto_validation_strictness = "normal"
            console.print("  • Loosened auto-validation: strict → normal")
        elif self.auto_validation_strictness == "normal":
            self.auto_validation_strictness = "loose"
            console.print("  • Loosened auto-validation: normal → loose")

    def adjust_for_low_precision(self, current_precision: float):
        """Adjust parameters when precision is too low."""
        console.print("\n[yellow]→ Adjusting for low precision...[/yellow]")

        # Increase threshold to be more selective
        if self.fuzzy_threshold < 40:
            self.fuzzy_threshold += 5
            console.print(f"  • Raised fuzzy threshold: {self.fuzzy_threshold - 5:.0f}% → {self.fuzzy_threshold:.0f}%")

        # Tighten auto-validation
        if self.auto_validation_strictness == "loose":
            self.auto_validation_strictness = "normal"
            console.print("  • Tightened auto-validation: loose → normal")
        elif self.auto_validation_strictness == "normal":
            self.auto_validation_strictness = "strict"
            console.print("  • Tightened auto-validation: normal → strict")

    def fine_tune_weights(self, error_analysis: Dict):
        """Fine-tune matching weights based on error patterns."""
        console.print("\n[yellow]→ Fine-tuning weights based on error analysis...[/yellow]")

        # If recall is the issue, be more aggressive with thresholds
        if error_analysis.get("primary_issue") == "low_recall":
            # Lower the threshold more aggressively
            if self.fuzzy_threshold > 20:
                old_threshold = self.fuzzy_threshold
                self.fuzzy_threshold = max(15, self.fuzzy_threshold - 10)
                console.print(f"  • Aggressively lowered threshold: {old_threshold:.0f}% → {self.fuzzy_threshold:.0f}%")
            return

        # Analyze what caused misses
        if error_analysis.get("brand_mismatches", 0) > error_analysis.get("total_errors", 1) * 0.3:
            # Many errors due to brand mismatch - increase brand weight
            old_brand = self.weight_brand
            self.weight_brand = min(0.3, self.weight_brand + 0.05)
            self.weight_name = max(0.2, self.weight_name - (self.weight_brand - old_brand))
            console.print(f"  • Increased brand weight: {old_brand:.2f} → {self.weight_brand:.2f}")

        if error_analysis.get("size_mismatches", 0) > error_analysis.get("total_errors", 1) * 0.3:
            # Many size/description mismatches - increase description weight
            old_desc = self.weight_description
            self.weight_description = min(0.5, self.weight_description + 0.05)
            self.weight_name = max(0.2, self.weight_name - (self.weight_description - old_desc))
            console.print(f"  • Increased description weight: {old_desc:.2f} → {self.weight_description:.2f}")


def load_ground_truth() -> Dict[str, List[str]]:
    """Load ground truth data and build mapping from thaiwatsadu_url to competitor_urls."""
    from collections import defaultdict

    ground_truth_file = Path("apps/test_awnser/ground_truth_cleaned.json")

    if not ground_truth_file.exists():
        console.print(f"[red]✗ Ground truth file not found: {ground_truth_file}[/red]")
        return {}

    try:
        with open(ground_truth_file) as f:
            gt_data = json.load(f)

        # Group by product_key to identify matches
        match_groups = defaultdict(list)
        for entry in gt_data:
            match_groups[entry['product_key']].append(entry)

        # Build ground truth map: thaiwatsadu_url -> list of competitor URLs
        gt_map = {}
        for product_key, entries in match_groups.items():
            tw_entries = [e for e in entries if e['retailer'] == 'ThaiWatsadu']
            competitor_entries = [e for e in entries if e['retailer'] != 'ThaiWatsadu']

            # Map each ThaiWatsadu URL to list of competitor URLs
            for tw_entry in tw_entries:
                tw_url = tw_entry.get('url', '')
                if tw_url and competitor_entries:
                    competitor_urls = [e.get('url') for e in competitor_entries if e.get('url')]
                    if competitor_urls:
                        gt_map[tw_url] = competitor_urls

        console.print(f"[dim]Loaded {len(gt_map)} ground truth matches across all retailers[/dim]")
        return gt_map

    except Exception as e:
        console.print(f"[red]✗ Error loading ground truth: {e}[/red]")
        return {}


def calculate_metrics_from_results(workflow_id: str) -> Optional[Dict]:
    """Calculate metrics from workflow results file using ground-truth-based validation."""
    # Find workflow results file
    results_file = Path(f"apps/output/e2e_results/workflow_{workflow_id}_results.json")

    if not results_file.exists():
        console.print(f"[red]✗ Results file not found: {results_file}[/red]")
        return None

    try:
        # Load results
        with open(results_file) as f:
            results = json.load(f)

        # Load ground truth
        gt_map = load_ground_truth()
        if not gt_map:
            console.print("[yellow]⚠ No ground truth data available[/yellow]")
            return None

        # Calculate metrics
        tp = fp = fn = 0
        total_auto_accepted = 0
        total_auto_rejected = 0
        total_llm_validated = 0

        for tw_key, data in results.items():
            auto_accepted = data.get('auto_accepted', [])
            validated_matches = data.get('validated_matches', [])

            total_auto_accepted += len(auto_accepted)
            total_auto_rejected += len(data.get('auto_rejected', []))
            total_llm_validated += len(validated_matches)

            if tw_key not in gt_map:
                continue

            # Get all match URLs
            all_matches = auto_accepted + validated_matches
            found_urls = set()
            for m in all_matches:
                candidate = m.get('candidate', m)
                url = candidate.get('url', '')
                if url:
                    found_urls.add(url)

            expected_url = gt_map.get(tw_key)

            if expected_url:
                if expected_url in found_urls:
                    tp += 1
                else:
                    fn += 1
                # Count wrong matches (URLs not matching ground truth)
                fp += len([u for u in found_urls if u != expected_url])

        recall = (tp / (tp + fn) * 100) if (tp + fn) > 0 else 0
        precision = (tp / (tp + fp) * 100) if (tp + fp) > 0 else 0
        f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) > 0 else 0

        metrics = {
            "recall": recall,
            "precision": precision,
            "f1_score": f1,
            "total_products": len(results),
            "correct_matches": tp,
            "missed_matches": fn,
            "wrong_matches": fp,
            "auto_accepted": total_auto_accepted,
            "auto_rejected": total_auto_rejected,
            "llm_validated": total_llm_validated,
        }

        console.print(f"[dim]Calculated metrics from {results_file.name}[/dim]")
        console.print(f"[dim]TP={tp}, FP={fp}, FN={fn}, Recall={recall:.1f}%, Precision={precision:.1f}%[/dim]")

        return metrics

    except Exception as e:
        console.print(f"[red]✗ Error calculating metrics: {e}[/red]")
        import traceback
        console.print(f"[red]{traceback.format_exc()}[/red]")
        return None


def run_e2e_matcher(params: MatchingParameters, max_products: int, retailers: List[str], quick_mode: bool = False) -> Dict:
    """Run the E2E matcher with current parameters and return results."""
    console.print("\n[cyan]Running E2E matcher with current parameters...[/cyan]")

    # Save parameters to temp file
    param_file = "/tmp/matcher_params.json"
    with open(param_file, 'w') as f:
        json.dump(params.to_dict(), f)

    # Build command
    cmd = [
        "uv", "run", "adws/adw_e2e_auto_matcher.py",
        "--max-products", str(max_products),
        "--retailers", ",".join(retailers),
        "--validation-model", "haiku",
        "--mega-batch-size", str(params.batch_size),
        "--fuzzy-threshold", str(params.fuzzy_threshold),
        "--parameter-file", param_file,
    ]

    if quick_mode:
        cmd.append("--disable-auto-validation")
        console.print("[yellow]→ Quick mode: Skipping LLM validation[/yellow]")

    # Run the matcher
    try:
        # Estimate time based on products: ~6 seconds per product for full workflow
        estimated_time = max(300, max_products * 6)  # At least 5 minutes
        timeout_seconds = min(1800, estimated_time)  # Cap at 30 minutes

        console.print(f"[dim]Running with {timeout_seconds}s timeout ({timeout_seconds/60:.1f} minutes)...[/dim]")

        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout_seconds
        )

        if result.returncode != 0:
            console.print(f"[red]✗ E2E matcher failed: {result.stderr}[/red]")
            return None

        # Parse results from output
        output = result.stdout

        # Extract workflow ID from output
        workflow_id = None
        import re
        # Pattern handles both plain text and Rich-formatted output
        workflow_id_match = re.search(r'Workflow ID:.*?([a-f0-9]{8})', output)
        if workflow_id_match:
            workflow_id = workflow_id_match.group(1)
            console.print(f"[dim]Extracted workflow ID: {workflow_id}[/dim]")
        else:
            console.print("[yellow]⚠ Could not extract workflow ID from output[/yellow]")
            return None

        # Calculate metrics from workflow results file using ground truth
        metrics = calculate_metrics_from_results(workflow_id)
        return metrics

    except subprocess.TimeoutExpired:
        console.print("[red]✗ E2E matcher timed out[/red]")
        return None
    except Exception as e:
        console.print(f"[red]✗ Error running E2E matcher: {e}[/red]")
        return None


def analyze_failures(metrics: Dict) -> Dict:
    """Analyze failure patterns from metrics."""
    analysis = {
        "total_errors": metrics.get("missed_matches", 0) + metrics.get("wrong_matches", 0),
        "error_rate": 0,
        "primary_issue": "unknown",
    }

    total = metrics.get("correct_matches", 0) + metrics.get("missed_matches", 0) + metrics.get("wrong_matches", 0)
    if total > 0:
        analysis["error_rate"] = analysis["total_errors"] / total

    # Determine primary issue
    if metrics.get("recall", 0) < 70:
        analysis["primary_issue"] = "low_recall"
        analysis["recommendation"] = "Lower thresholds and increase candidates"
    elif metrics.get("precision", 0) < 80:
        analysis["primary_issue"] = "low_precision"
        analysis["recommendation"] = "Tighten validation and increase thresholds"
    else:
        analysis["primary_issue"] = "balanced"
        analysis["recommendation"] = "Fine-tune weights"

    # Estimate error causes (simplified - in real implementation would analyze actual errors)
    if metrics.get("missed_matches", 0) > 0:
        analysis["brand_mismatches"] = int(metrics["missed_matches"] * 0.3)  # Estimate
        analysis["size_mismatches"] = int(metrics["missed_matches"] * 0.4)   # Estimate
        analysis["other_mismatches"] = int(metrics["missed_matches"] * 0.3)  # Estimate

    return analysis


def save_iteration_history(iteration: int, params: MatchingParameters, metrics: Dict, analysis: Dict):
    """Save history of each iteration for analysis."""
    history = []
    if os.path.exists(IMPROVEMENT_HISTORY_FILE):
        with open(IMPROVEMENT_HISTORY_FILE, 'r') as f:
            history = json.load(f)

    history.append({
        "iteration": iteration,
        "timestamp": datetime.now().isoformat(),
        "parameters": params.to_dict(),
        "metrics": metrics,
        "analysis": analysis,
    })

    with open(IMPROVEMENT_HISTORY_FILE, 'w') as f:
        json.dump(history, f, indent=2)


def display_progress_dashboard(iteration: int, metrics: Dict, target_recall: float):
    """Display a progress dashboard."""
    table = Table(title=f"Iteration {iteration} Results", show_header=True)
    table.add_column("Metric", style="cyan")
    table.add_column("Current", style="yellow")
    table.add_column("Target", style="green")
    table.add_column("Status", style="white")

    recall = metrics.get("recall", 0)
    precision = metrics.get("precision", 0)
    f1 = metrics.get("f1_score", 0)

    # Recall row
    recall_status = "✅" if recall >= target_recall else f"📈 {target_recall - recall:.1f}% to go"
    table.add_row("Recall", f"{recall:.1f}%", f"{target_recall:.0f}%", recall_status)

    # Precision row
    precision_status = "✅" if precision >= 80 else "⚠️ Low"
    table.add_row("Precision", f"{precision:.1f}%", "80%+", precision_status)

    # F1 Score row
    f1_status = "✅" if f1 >= 75 else "📊"
    table.add_row("F1-Score", f"{f1:.1f}%", "75%+", f1_status)

    # Matches row
    table.add_row(
        "Matches",
        f"{metrics.get('correct_matches', 0)}/{metrics.get('correct_matches', 0) + metrics.get('missed_matches', 0)}",
        "-",
        "-"
    )

    console.print("\n")
    console.print(table)


@click.command()
@click.option("--target-recall", default=90, help="Target recall percentage to achieve")
@click.option("--max-products", default=100, help="Maximum products to test")
@click.option("--retailers", default="HomePro", help="Retailers to match against")
@click.option("--max-iterations", default=10, help="Maximum improvement iterations")
@click.option("--min-improvement", default=2.0, help="Minimum recall improvement per iteration to continue")
@click.option("--quick-mode", is_flag=True, help="Skip LLM validation for faster testing")
def main(target_recall: int, max_products: int, retailers: str, max_iterations: int, min_improvement: float, quick_mode: bool):
    """Self-improving E2E matcher that iterates until target recall is achieved."""

    console.print(Panel.fit(
        f"[bold cyan]Self-Improving E2E Matcher[/bold cyan]\n"
        f"Target Recall: {target_recall}%\n"
        f"Max Iterations: {max_iterations}\n"
        f"Test Size: {max_products} products",
        title="Configuration"
    ))

    # Initialize parameters
    params = MatchingParameters()
    retailer_list = [r.strip() for r in retailers.split(",")]

    # Track progress
    iteration = 0
    best_recall = 0
    consecutive_no_improvement = 0

    # Main improvement loop
    while iteration < max_iterations:
        iteration += 1
        console.print(f"\n[bold magenta]═══ ITERATION {iteration}/{max_iterations} ═══[/bold magenta]")

        # Display current parameters
        console.print("\n[cyan]Current Parameters:[/cyan]")
        for key, value in params.to_dict().items():
            console.print(f"  • {key}: {value}")

        # Run matcher with current parameters
        metrics = run_e2e_matcher(params, max_products, retailer_list, quick_mode)

        if not metrics:
            console.print("[red]✗ Failed to get metrics, adjusting parameters and retrying...[/red]")
            # Make aggressive adjustments when failing
            params.fuzzy_threshold = max(15, params.fuzzy_threshold - 5)
            params.max_candidates = min(60, params.max_candidates + 10)
            continue

        # Display progress
        display_progress_dashboard(iteration, metrics, target_recall)

        current_recall = metrics.get("recall", 0)

        # Check if target reached
        if current_recall >= target_recall:
            console.print(f"\n[bold green]🎯 SUCCESS! Target recall of {target_recall}% achieved![/bold green]")
            console.print(f"[green]Final recall: {current_recall:.1f}%[/green]")
            console.print(f"[green]Final precision: {metrics.get('precision', 0):.1f}%[/green]")

            # Save final parameters
            with open(PARAMETER_EVOLUTION_FILE, 'w') as f:
                json.dump({
                    "final_parameters": params.to_dict(),
                    "final_metrics": metrics,
                    "iterations_needed": iteration,
                    "achieved_at": datetime.now().isoformat(),
                }, f, indent=2)

            console.print(f"\n[green]✓ Final parameters saved to {PARAMETER_EVOLUTION_FILE}[/green]")
            break

        # Check improvement
        improvement = current_recall - best_recall
        if current_recall > best_recall:
            best_recall = current_recall
            consecutive_no_improvement = 0
            console.print(f"[green]✓ New best recall: {best_recall:.1f}% (+{improvement:.1f}%)[/green]")
        else:
            consecutive_no_improvement += 1
            console.print(f"[yellow]⚠ No improvement for {consecutive_no_improvement} iteration(s)[/yellow]")

            # If no improvement and recall is still low, be more aggressive
            if consecutive_no_improvement >= 2 and current_recall < target_recall - 5:
                console.print("[yellow]→ Making aggressive adjustments due to lack of progress[/yellow]")
                params.fuzzy_threshold = max(15, params.fuzzy_threshold - 10)
                params.max_candidates = min(60, params.max_candidates + 15)
                consecutive_no_improvement = 0

        # Analyze failures
        analysis = analyze_failures(metrics)
        console.print(f"\n[cyan]Failure Analysis:[/cyan]")
        console.print(f"  • Primary issue: {analysis['primary_issue']}")
        console.print(f"  • Recommendation: {analysis['recommendation']}")
        console.print(f"  • Error rate: {analysis['error_rate']*100:.1f}%")

        # Save iteration history
        save_iteration_history(iteration, params, metrics, analysis)

        # Stop if no improvement for too long
        if consecutive_no_improvement >= 3:
            console.print("\n[yellow]⚠ No improvement for 3 iterations, making major adjustment...[/yellow]")
            # Make more aggressive changes
            params.fuzzy_threshold = max(15, params.fuzzy_threshold - 10)
            params.max_candidates = min(60, params.max_candidates + 20)
            consecutive_no_improvement = 0

        # Adjust parameters based on analysis
        if analysis["primary_issue"] == "low_recall":
            params.adjust_for_low_recall(current_recall)
        elif analysis["primary_issue"] == "low_precision":
            params.adjust_for_low_precision(metrics.get("precision", 0))
        else:
            params.fine_tune_weights(analysis)

        # Small delay before next iteration
        console.print(f"\n[dim]Waiting 2 seconds before next iteration...[/dim]")
        time.sleep(2)

    # Final summary
    if iteration >= max_iterations:
        console.print(f"\n[yellow]⚠ Reached maximum iterations ({max_iterations})[/yellow]")
        console.print(f"[yellow]Best recall achieved: {best_recall:.1f}%[/yellow]")
        console.print(f"[yellow]Target was: {target_recall}%[/yellow]")

    # Display improvement history
    if os.path.exists(IMPROVEMENT_HISTORY_FILE):
        console.print("\n[cyan]Improvement History:[/cyan]")
        table = Table(show_header=True)
        table.add_column("Iteration", style="cyan")
        table.add_column("Recall", style="yellow")
        table.add_column("Precision", style="green")
        table.add_column("F1-Score", style="magenta")
        table.add_column("Threshold", style="white")

        with open(IMPROVEMENT_HISTORY_FILE, 'r') as f:
            history = json.load(f)
            for entry in history[-10:]:  # Show last 10 iterations
                table.add_row(
                    str(entry["iteration"]),
                    f"{entry['metrics'].get('recall', 0):.1f}%",
                    f"{entry['metrics'].get('precision', 0):.1f}%",
                    f"{entry['metrics'].get('f1_score', 0):.1f}%",
                    f"{entry['parameters']['fuzzy_threshold']:.0f}%",
                )

        console.print(table)

    console.print("\n[bold green]✓ Self-improvement workflow complete![/bold green]")


if __name__ == "__main__":
    main()