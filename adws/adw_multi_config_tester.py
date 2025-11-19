#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = [
#   "rich",
#   "click",
# ]
# ///
"""
Multi-Configuration E2E Matcher Tester - OPTIMIZED FOR 90% RECALL

This script systematically tests multiple E2E matcher configurations in parallel
to reach 90% recall target from proven 60% baseline.

Strategy:
- Start with proven baseline: haiku_t10_c35 (60% recall, text-only)
- Add attributes progressively (15-35% weights)
- Test aggressive fuzzy thresholds (5 vs 10)
- No image matching (too slow, not used by LLM)
- Focus on fast iterations with 30 products

Features:
- Parallel execution of 10 test configurations
- Real-time progress tracking with Rich console
- Comprehensive metrics extraction and comparison
- JSON export with timestamps and detailed results
- Automatic identification of best configurations

Usage Examples:
    # Basic run (8 parallel workers, 10 configurations)
    ./adws/adw_multi_config_tester.py

    # Custom number of parallel workers
    ./adws/adw_multi_config_tester.py --max-workers 5

    # Dry run to preview configurations
    ./adws/adw_multi_config_tester.py --dry-run

    # Verbose mode with detailed output
    ./adws/adw_multi_config_tester.py --verbose

Test Configurations:
    9 configurations targeting 90% recall (Haiku only - fast & cost-effective):
    1. Baseline (text-only, 60% recall)
    2-6. Attributes at 15%, 20%, 25%, 30%, 35%
    7-8. Aggressive fuzzy threshold (5) with attributes
    9. More candidates (50) with attributes

Performance:
    - Each test: ~20-60 seconds (10 products, Haiku, no images)
    - Total runtime: ~3-6 minutes (with 3 parallel workers)
    - Expected recall improvement: 60% → 80-90%

Output:
    - apps/output/multi_config_test_results.json (latest results)
    - apps/output/multi_config_test_results_{timestamp}.json (backup)
    - apps/output/multi_config_test/{config_name}/ (per-config outputs)
"""

import subprocess
import json
import re
import time
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from dataclasses import dataclass, asdict
from typing import Optional, Dict, List, Any

import click
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn, TimeElapsedColumn

# Initialize Rich console
console = Console()


@dataclass
class Config:
    """Configuration for E2E matcher test"""
    name: str
    validation_model: str
    fuzzy_threshold: float
    max_candidates: int
    use_attributes: bool = False
    use_images: bool = False
    smart_image_matching: bool = False
    attribute_weight: float = 0.15
    image_weight: float = 0.20


# Test configurations - OPTIMIZED FOR 90% RECALL TARGET
# Base: haiku_t10_c35 achieved 60% recall (text-only)
# Strategy: Add attributes progressively, no images (too slow, not in LLM)
TEST_CONFIGS = [
    # 1. Proven baseline (60% recall) - text only
    Config(name="baseline_text_only", validation_model="haiku", fuzzy_threshold=10, max_candidates=35,
           use_attributes=False, use_images=False),

    # 2-6. Add attributes progressively (expect +10-20pp recall each step)
    Config(name="attr_15pct", validation_model="haiku", fuzzy_threshold=10, max_candidates=35,
           use_attributes=True, use_images=False, attribute_weight=0.15),

    Config(name="attr_20pct", validation_model="haiku", fuzzy_threshold=10, max_candidates=35,
           use_attributes=True, use_images=False, attribute_weight=0.20),

    Config(name="attr_25pct", validation_model="haiku", fuzzy_threshold=10, max_candidates=35,
           use_attributes=True, use_images=False, attribute_weight=0.25),

    Config(name="attr_30pct", validation_model="haiku", fuzzy_threshold=10, max_candidates=35,
           use_attributes=True, use_images=False, attribute_weight=0.30),

    Config(name="attr_35pct", validation_model="haiku", fuzzy_threshold=10, max_candidates=35,
           use_attributes=True, use_images=False, attribute_weight=0.35),

    # 7-8. More aggressive fuzzy thresholds (higher recall)
    Config(name="aggressive_t5_attr25", validation_model="haiku", fuzzy_threshold=5, max_candidates=35,
           use_attributes=True, use_images=False, attribute_weight=0.25),

    Config(name="aggressive_t5_attr30", validation_model="haiku", fuzzy_threshold=5, max_candidates=35,
           use_attributes=True, use_images=False, attribute_weight=0.30),

    # 9. More candidates (cast wider net)
    Config(name="wide_net_c50_attr30", validation_model="haiku", fuzzy_threshold=10, max_candidates=50,
           use_attributes=True, use_images=False, attribute_weight=0.30),
]

# Common parameters for all tests
COMMON_PARAMS = {
    "max_products": 10,  # Small sample for fast iteration (proven baseline: 60% recall)
    "retailers": ["HomePro"],
    "disable_auto_validation": True,
    "product_sampling": "random",  # Random sampling for better coverage
}


def parse_metrics_from_output(stdout: str, stderr: str) -> Dict[str, Optional[float]]:
    """
    Parse metrics from E2E matcher output

    Looks for metrics in stdout/stderr using regex patterns.
    Converts percentages to floats (0-100 range).

    Args:
        stdout: Standard output from subprocess
        stderr: Standard error from subprocess

    Returns:
        Dict with recall, precision, f1_score (None if not found)
    """
    metrics = {"recall": None, "precision": None, "f1_score": None}

    # Combine stdout and stderr for searching
    output = stdout + "\n" + stderr

    # Regex patterns for metrics (handles both "85.5%" and "0.855" formats)
    patterns = {
        "recall": r'Recall:?\s*([\d.]+)%?',
        "precision": r'Precision:?\s*([\d.]+)%?',
        "f1_score": r'F1[- ]?[Ss]core:?\s*([\d.]+)%?',
    }

    for metric_name, pattern in patterns.items():
        match = re.search(pattern, output, re.IGNORECASE)
        if match:
            value = float(match.group(1))
            # Convert to percentage if value is 0-1 range
            if value <= 1.0:
                value = value * 100
            metrics[metric_name] = value

    # If metrics not found in output, try reading from .auto_validated.json
    if all(v is None for v in metrics.values()):
        try:
            auto_validated_path = Path("apps/output/.auto_validated.json")
            if auto_validated_path.exists():
                with open(auto_validated_path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    stats = data.get("stats", {})
                    if "recall" in stats:
                        metrics["recall"] = stats["recall"] * 100 if stats["recall"] <= 1.0 else stats["recall"]
                    if "precision" in stats:
                        metrics["precision"] = stats["precision"] * 100 if stats["precision"] <= 1.0 else stats["precision"]
                    if "f1_score" in stats or "f1" in stats:
                        f1 = stats.get("f1_score", stats.get("f1"))
                        metrics["f1_score"] = f1 * 100 if f1 <= 1.0 else f1
        except Exception as e:
            console.print(f"[yellow]Warning: Failed to read .auto_validated.json: {e}[/yellow]")

    return metrics


def run_single_test(config: Config, output_dir: Path, verbose: bool = False) -> Dict[str, Any]:
    """
    Run E2E matcher for a single configuration

    Args:
        config: Test configuration
        output_dir: Base output directory for test results
        verbose: Show detailed output

    Returns:
        Dict with config, metrics, execution_time, success, stdout, stderr, error
    """
    start_time = time.time()

    # Create config-specific output directory
    config_output_dir = output_dir / config.name
    config_output_dir.mkdir(parents=True, exist_ok=True)

    # Build command
    cmd = [
        "uv", "run",
        "adws/adw_e2e_auto_matcher.py",
        "--max-products", str(COMMON_PARAMS["max_products"]),
        "--retailers", *COMMON_PARAMS["retailers"],
        "--disable-auto-validation",
        "--product-sampling", COMMON_PARAMS["product_sampling"],
        "--validation-model", config.validation_model,
        "--fuzzy-threshold", str(config.fuzzy_threshold),
        "--max-candidates", str(config.max_candidates),
        "--mega-batch-size", "2",
    ]

    # Add multi-modal flags if enabled
    if config.use_attributes:
        cmd.extend(["--use-attributes", "--attribute-weight", str(config.attribute_weight)])
    else:
        cmd.append("--no-attributes")  # Explicitly disable attributes for baseline

    if config.use_images:
        cmd.extend(["--use-images", "--image-weight", str(config.image_weight)])

        if config.smart_image_matching:
            cmd.append("--smart-image-matching")

    if verbose:
        console.print(f"[dim]Running: {' '.join(cmd)}[/dim]")

    # Run subprocess with timeout and retry logic
    result_dict = {
        "config": asdict(config),
        "metrics": {"recall": None, "precision": None, "f1_score": None},
        "execution_time": 0.0,
        "success": False,
        "stdout": "",
        "stderr": "",
        "error": None,
    }

    max_retries = 2
    for attempt in range(max_retries):
        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=900,  # 15 minute timeout
                cwd=Path.cwd(),
            )

            execution_time = time.time() - start_time

            # Parse metrics from output
            metrics = parse_metrics_from_output(result.stdout, result.stderr)

            # Check if test was successful
            success = result.returncode == 0 and any(v is not None for v in metrics.values())

            result_dict.update({
                "metrics": metrics,
                "execution_time": execution_time,
                "success": success,
                "stdout": result.stdout[-500:] if result.stdout else "",  # Last 500 chars
                "stderr": result.stderr[-500:] if result.stderr else "",
                "error": None if success else f"Exit code: {result.returncode}",
            })

            # If successful or non-retryable error, break
            if success or result.returncode not in [1, -1]:
                break

            # Retry on transient failures
            if attempt < max_retries - 1:
                console.print(f"[yellow]Retrying {config.name} (attempt {attempt + 2}/{max_retries})...[/yellow]")
                time.sleep(10)

        except subprocess.TimeoutExpired:
            execution_time = time.time() - start_time
            result_dict.update({
                "execution_time": execution_time,
                "success": False,
                "error": "Timeout after 600 seconds",
            })
            console.print(f"[red]Timeout for {config.name}[/red]")
            break

        except Exception as e:
            execution_time = time.time() - start_time
            result_dict.update({
                "execution_time": execution_time,
                "success": False,
                "error": f"Exception: {str(e)}",
            })
            console.print(f"[red]Error in {config.name}: {e}[/red]")
            break

    return result_dict


def run_all_tests(configs: List[Config], max_workers: int = 3, verbose: bool = False) -> List[Dict[str, Any]]:
    """
    Run all test configurations in parallel

    Args:
        configs: List of test configurations
        max_workers: Maximum parallel workers
        verbose: Show detailed output

    Returns:
        List of result dictionaries
    """
    output_dir = Path("apps/output/multi_config_test")
    output_dir.mkdir(parents=True, exist_ok=True)

    # Display configuration panel
    config_info = f"""
[bold]Test Configurations:[/bold] {len(configs)}
[bold]Max Parallel Workers:[/bold] {max_workers}
[bold]Common Parameters:[/bold]
  - Max Products: {COMMON_PARAMS['max_products']}
  - Retailers: {', '.join(COMMON_PARAMS['retailers'])}
  - Product Sampling: {COMMON_PARAMS['product_sampling']}
  - Auto-validation: Disabled

[bold]Estimated Runtime:[/bold] 6-10 minutes (with 3 workers)
[bold]Output Directory:[/bold] {output_dir}
    """.strip()

    console.print(Panel(config_info, title="Multi-Config Test Setup", border_style="cyan"))
    console.print()

    results = []

    # Use ThreadPoolExecutor for parallel execution
    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        TextColumn("[progress.percentage]{task.percentage:>3.0f}%"),
        TimeElapsedColumn(),
        console=console,
    ) as progress:

        task = progress.add_task("[cyan]Running tests...", total=len(configs))

        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            # Submit all tests
            future_to_config = {
                executor.submit(run_single_test, cfg, output_dir, verbose): cfg
                for cfg in configs
            }

            # Process as they complete
            for future in as_completed(future_to_config):
                config = future_to_config[future]
                try:
                    result = future.result()
                    results.append(result)

                    # Display real-time result
                    if result["success"]:
                        metrics = result["metrics"]
                        console.print(
                            f"[green]✓[/green] {config.name:15} | "
                            f"Recall: {metrics['recall']:5.1f}% | "
                            f"Precision: {metrics['precision']:5.1f}% | "
                            f"F1: {metrics['f1_score']:5.1f}% | "
                            f"Time: {result['execution_time']:.1f}s"
                        )
                    else:
                        console.print(
                            f"[red]✗[/red] {config.name:15} | "
                            f"Error: {result['error']}"
                        )

                except Exception as e:
                    console.print(f"[red]Exception processing {config.name}: {e}[/red]")
                    results.append({
                        "config": asdict(config),
                        "metrics": {"recall": None, "precision": None, "f1_score": None},
                        "execution_time": 0.0,
                        "success": False,
                        "stdout": "",
                        "stderr": "",
                        "error": f"Future exception: {str(e)}",
                    })

                progress.update(task, advance=1)

    console.print()
    return results


def display_results_table(results: List[Dict[str, Any]]) -> None:
    """
    Display results in a formatted table

    Sorted by recall (descending), then F1-score, then precision.
    Highlights best configuration and uses color coding for metrics.

    Args:
        results: List of test results
    """
    # Sort by recall (desc), f1 (desc), precision (desc)
    sorted_results = sorted(
        results,
        key=lambda r: (
            r["metrics"]["recall"] if r["metrics"]["recall"] is not None else -1,
            r["metrics"]["f1_score"] if r["metrics"]["f1_score"] is not None else -1,
            r["metrics"]["precision"] if r["metrics"]["precision"] is not None else -1,
        ),
        reverse=True,
    )

    # Create table
    table = Table(title="Multi-Configuration Test Results", show_header=True, header_style="bold magenta")
    table.add_column("Rank", style="dim", width=5)
    table.add_column("Configuration", style="cyan", width=15)
    table.add_column("Model", width=8)
    table.add_column("Threshold", justify="right", width=9)
    table.add_column("Candidates", justify="right", width=10)
    table.add_column("Recall %", justify="right", width=9)
    table.add_column("Precision %", justify="right", width=12)
    table.add_column("F1-score %", justify="right", width=11)
    table.add_column("Time (s)", justify="right", width=8)
    table.add_column("Status", width=7)

    # Add rows
    for rank, result in enumerate(sorted_results, start=1):
        config = result["config"]
        metrics = result["metrics"]

        # Color code metrics
        def color_metric(value: Optional[float], thresholds: tuple) -> str:
            if value is None:
                return "[dim]N/A[/dim]"
            high, low = thresholds
            if value >= high:
                color = "green"
            elif value >= low:
                color = "yellow"
            else:
                color = "red"
            return f"[{color}]{value:.1f}[/{color}]"

        recall_str = color_metric(metrics["recall"], (70, 50))
        precision_str = color_metric(metrics["precision"], (60, 40))
        f1_str = color_metric(metrics["f1_score"], (65, 45))

        # Status icon
        status = "[green]✓[/green]" if result["success"] else "[red]✗[/red]"

        # Highlight best configuration (rank 1)
        style = "bold green" if rank == 1 else None

        table.add_row(
            str(rank),
            config["name"],
            config["validation_model"],
            str(config["fuzzy_threshold"]),
            str(config["max_candidates"]),
            recall_str,
            precision_str,
            f1_str,
            f"{result['execution_time']:.1f}",
            status,
            style=style,
        )

    console.print(table)
    console.print()

    # Display summary statistics
    successful_results = [r for r in results if r["success"]]

    if successful_results:
        best_recall = max(successful_results, key=lambda r: r["metrics"]["recall"] or 0)
        best_precision = max(successful_results, key=lambda r: r["metrics"]["precision"] or 0)
        best_f1 = max(successful_results, key=lambda r: r["metrics"]["f1_score"] or 0)

        avg_recall = sum(r["metrics"]["recall"] for r in successful_results if r["metrics"]["recall"]) / len(successful_results)
        avg_precision = sum(r["metrics"]["precision"] for r in successful_results if r["metrics"]["precision"]) / len(successful_results)
        avg_f1 = sum(r["metrics"]["f1_score"] for r in successful_results if r["metrics"]["f1_score"]) / len(successful_results)

        summary = f"""
[bold]Best Configurations:[/bold]
  • Recall: {best_recall['config']['name']} ({best_recall['metrics']['recall']:.1f}%)
  • Precision: {best_precision['config']['name']} ({best_precision['metrics']['precision']:.1f}%)
  • F1-score: {best_f1['config']['name']} ({best_f1['metrics']['f1_score']:.1f}%)

[bold]Average Metrics:[/bold]
  • Recall: {avg_recall:.1f}%
  • Precision: {avg_precision:.1f}%
  • F1-score: {avg_f1:.1f}%
        """.strip()

        console.print(Panel(summary, title="Summary Statistics", border_style="green"))
    else:
        console.print("[red]No successful tests to summarize[/red]")


def save_results_to_json(results: List[Dict[str, Any]], output_path: Path) -> None:
    """
    Save results to JSON file with comprehensive metadata

    Args:
        results: List of test results
        output_path: Path to save JSON file
    """
    # Sort results by recall (descending)
    sorted_results = sorted(
        results,
        key=lambda r: r["metrics"]["recall"] if r["metrics"]["recall"] is not None else -1,
        reverse=True,
    )

    # Calculate summary stats
    successful_tests = [r for r in results if r["success"]]
    total_execution_time = sum(r["execution_time"] for r in results)

    # Find best configurations
    best_configs = {}
    if successful_tests:
        best_configs = {
            "best_recall": max(successful_tests, key=lambda r: r["metrics"]["recall"] or 0),
            "best_precision": max(successful_tests, key=lambda r: r["metrics"]["precision"] or 0),
            "best_f1_score": max(successful_tests, key=lambda r: r["metrics"]["f1_score"] or 0),
        }

    # Build comprehensive results
    output_data = {
        "timestamp": datetime.now().isoformat(),
        "test_summary": {
            "total_configs": len(results),
            "successful_tests": len(successful_tests),
            "failed_tests": len(results) - len(successful_tests),
            "total_execution_time": total_execution_time,
        },
        "common_parameters": COMMON_PARAMS,
        "test_results": sorted_results,
        "best_configurations": best_configs,
    }

    # Save to main output file
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, 'w', encoding='utf-8') as f:
        json.dump(output_data, f, indent=2, ensure_ascii=False)

    console.print(f"[green]Results saved to: {output_path}[/green]")

    # Create timestamped backup
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_path = output_path.parent / f"multi_config_test_results_{timestamp}.json"
    with open(backup_path, 'w', encoding='utf-8') as f:
        json.dump(output_data, f, indent=2, ensure_ascii=False)

    console.print(f"[dim]Backup saved to: {backup_path}[/dim]")


@click.command()
@click.option(
    "--max-workers",
    type=int,
    default=3,
    help="Maximum number of parallel workers (default: 3)",
)
@click.option(
    "--output-file",
    type=click.Path(),
    default="apps/output/multi_config_test_results.json",
    help="Output JSON file path (default: apps/output/multi_config_test_results.json)",
)
@click.option(
    "--dry-run",
    is_flag=True,
    help="Show configurations without running tests",
)
@click.option(
    "--verbose",
    is_flag=True,
    help="Show detailed output during execution",
)
def main(max_workers: int, output_file: str, dry_run: bool, verbose: bool) -> None:
    """
    Multi-Configuration E2E Matcher Tester

    Systematically tests multiple E2E matcher configurations in parallel
    to identify optimal parameter combinations for recall/precision tradeoffs.
    """
    # Display welcome panel
    welcome_text = """
[bold cyan]Multi-Configuration E2E Matcher Tester[/bold cyan]

Tests 6 configurations in parallel to find optimal parameters.
Explores model types, fuzzy thresholds, and max candidates.

Each test runs with 10 random products from HomePro.
    """.strip()

    console.print(Panel(welcome_text, border_style="cyan"))
    console.print()

    # Dry run: display configurations and exit
    if dry_run:
        console.print("[bold]Test Configurations:[/bold]")
        for i, config in enumerate(TEST_CONFIGS, start=1):
            console.print(
                f"{i}. [cyan]{config.name}[/cyan] | "
                f"Model: {config.validation_model} | "
                f"Threshold: {config.fuzzy_threshold} | "
                f"Candidates: {config.max_candidates}"
            )
        console.print()
        console.print(f"[bold]Common Parameters:[/bold] {COMMON_PARAMS}")
        console.print()
        console.print("[yellow]Dry run complete. No tests executed.[/yellow]")
        return

    # Run all tests
    try:
        results = run_all_tests(TEST_CONFIGS, max_workers=max_workers, verbose=verbose)

        # Display results table
        display_results_table(results)

        # Save results to JSON
        output_path = Path(output_file)
        save_results_to_json(results, output_path)

        # Display completion panel
        successful_count = sum(1 for r in results if r["success"])
        failed_count = len(results) - successful_count

        if successful_count > 0:
            best_result = max(results, key=lambda r: r["metrics"]["recall"] if r["metrics"]["recall"] else -1)
            best_config = best_result["config"]["name"]
            best_recall = best_result["metrics"]["recall"]

            completion_text = f"""
[bold]Tests Complete![/bold]

[green]✓ Successful: {successful_count}[/green]
[red]✗ Failed: {failed_count}[/red]

[bold]Recommendation:[/bold]
Best configuration: [cyan]{best_config}[/cyan]
Recall: [green]{best_recall:.1f}%[/green]

Results saved to: {output_path}
            """.strip()

            console.print(Panel(completion_text, border_style="green", title="Completion Summary"))
        else:
            console.print(Panel("[red]All tests failed. Check error messages above.[/red]", border_style="red"))

    except KeyboardInterrupt:
        console.print("\n[yellow]Tests interrupted by user[/yellow]")
    except Exception as e:
        console.print(f"\n[red]Unexpected error: {e}[/red]")
        raise


if __name__ == "__main__":
    main()
