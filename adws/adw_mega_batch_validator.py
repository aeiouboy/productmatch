#!/usr/bin/env python3
"""
# /// script
# requires-python = ">=3.11"
# dependencies = [
#   "rich>=13.0.0",
#   "python-dotenv>=1.0.0",
#   "pydantic>=2.0.0",
# ]
# ///

ADW: Mega Batch Validator

Automatically validates multiple pure LLM batch prompts using subprocess execution.

Key differences from manual validation (adw_pure_llm_matcher.py):
- Fully automated (no human-in-the-loop)
- Processes multiple batches in one Claude Code session
- Combines N consecutive batch prompts into a mega-prompt
- Executes via subprocess for cost efficiency
- Parses response and splits into individual validation files

Usage:
    uv run adws/adw_mega_batch_validator.py --start 1 --end 12
    uv run adws/adw_mega_batch_validator.py --start 5 --end 8 --batch-size 2
    uv run adws/adw_mega_batch_validator.py --help

Benefits:
- Single Claude Code session vs multiple API calls (cost savings)
- Optimal token usage with configurable batch sizes (recommended: 2-4)
- Automated validation of large prompt sets
- Progress tracking with Rich console output

Note:
- Default batch size is 3 (processes 3 batches per Claude session)
- Recommended range is 2-4 batches per mega-batch
- Larger batch sizes (5+) may cause validation failures due to complexity
"""

import json
import sys
import os
import re
import argparse
import uuid
from pathlib import Path
from typing import List, Dict, Optional, Any
from rich.console import Console
from rich.progress import track
from rich.table import Table
from rich.panel import Panel

# Import agent module - need to add adws to path
sys.path.insert(0, str(Path(__file__).parent))
from adw_modules.agent import (
    AgentPromptRequest,
    AgentPromptResponse,
    prompt_claude_code_with_retry,
)

console = Console()

# Configuration
PROMPTS_DIR = Path("apps/output/.claude_prompts")
VALIDATIONS_DIR = Path("apps/output/.claude_validations")
PROJECT_ROOT = Path(__file__).parent.parent


def generate_adw_id() -> str:
    """Generate unique 8-character ADW ID."""
    return str(uuid.uuid4())[:8]


def discover_batch_prompts(start: int, end: int) -> List[Path]:
    """
    Discover batch prompt files in the specified range.

    Args:
        start: Starting batch number (inclusive)
        end: Ending batch number (inclusive)

    Returns:
        Sorted list of Path objects for found batch prompts
    """
    found_batches = []

    # Scan for batch files in range
    for batch_num in range(start, end + 1):
        batch_file = PROMPTS_DIR / f"pure_llm_batch_{batch_num:03d}.md"
        if batch_file.exists():
            found_batches.append(batch_file)
        else:
            console.print(f"[yellow]Warning: Batch {batch_num} not found at {batch_file}[/yellow]")

    return sorted(found_batches)


def group_batches(batch_files: List[Path], batch_size: int) -> List[List[Path]]:
    """
    Group consecutive batch files into mega-batches.

    Args:
        batch_files: List of batch prompt file paths
        batch_size: Number of batches per mega-batch

    Returns:
        List of lists, where each inner list is a mega-batch group
    """
    mega_batches = []

    for i in range(0, len(batch_files), batch_size):
        mega_batch = batch_files[i:i + batch_size]
        mega_batches.append(mega_batch)

    return mega_batches


def extract_batch_number(batch_file: Path) -> int:
    """Extract batch number from filename."""
    match = re.search(r"pure_llm_batch_(\d+)\.md", batch_file.name)
    if match:
        return int(match.group(1))
    return 0


def build_mega_prompt(batch_files: List[Path]) -> str:
    """
    Build a mega-prompt combining multiple batch prompts.

    Args:
        batch_files: List of batch prompt files to combine

    Returns:
        Combined mega-prompt with clear batch separators and JSON schema
    """
    batch_numbers = [extract_batch_number(f) for f in batch_files]
    batch_range = f"{min(batch_numbers)}-{max(batch_numbers)}"

    # Header with instructions
    mega_prompt = f"""# MEGA BATCH VALIDATION

You are validating {len(batch_files)} batches (batches {batch_range}) of product matches.

## CRITICAL INSTRUCTIONS

1. **Process ALL batches below** - Each batch is clearly marked with "# BATCH N START"
2. **Return ONLY valid JSON** - No markdown, no code blocks, no explanations, no questions
3. **Use the exact schema below** - One mega_batch_results array containing batch_results objects
4. **Maintain batch numbers** - Each result must include the correct batch_number
5. **Do not ask for clarification** - Make your best judgment on each match and proceed

## EXPECTED RESPONSE FORMAT

```json
{{
  "mega_batch_results": [
    {{
      "batch_number": 1,
      "batch_results": [
        {{
          "thai_product_key": "abc123",
          "matches": [
            {{
              "candidate_key": "def456",
              "is_match": true,
              "confidence": 0.95,
              "reasoning": "Same brand, model, dimensions..."
            }}
          ]
        }}
      ]
    }},
    {{
      "batch_number": 2,
      "batch_results": [...]
    }}
  ]
}}
```

## VALIDATION RULES

For each candidate match:
- **is_match**: true if same exact product (not just similar), false otherwise
- **confidence**: 0.0-1.0 (how certain are you?)
- **reasoning**: Brief explanation (include key factors like brand, model, dimensions)

Consider:
- Same brand (accounting for variations: SOLO vs Solo, NIPPON vs Nippon Paint)
- Same model/SKU (not just similar products from same brand)
- Compatible specifications (size, type, features, dimensions)
- Thai naming conventions (unit variations, color variants)
- Visual similarity if images available

---

"""

    # Add each batch with clear separation
    for batch_file in batch_files:
        batch_num = extract_batch_number(batch_file)

        # Read batch content
        with open(batch_file, 'r', encoding='utf-8') as f:
            batch_content = f.read()

        # Add batch separator and content
        mega_prompt += f"\n\n{'='*80}\n"
        mega_prompt += f"# BATCH {batch_num} START\n"
        mega_prompt += f"{'='*80}\n\n"
        mega_prompt += batch_content
        mega_prompt += f"\n\n{'='*80}\n"
        mega_prompt += f"# BATCH {batch_num} END\n"
        mega_prompt += f"{'='*80}\n\n"

    # Footer reminder
    mega_prompt += f"""

---

## FINAL REMINDER

Return ONLY the JSON object with mega_batch_results array containing all {len(batch_files)} batch results.
No markdown formatting, no code blocks, no explanations - just raw JSON.
"""

    return mega_prompt


def execute_mega_prompt(mega_prompt: str, adw_id: str, mega_batch_num: int, model: str = "haiku") -> AgentPromptResponse:
    """
    Execute mega-prompt via Agent subprocess.

    Args:
        mega_prompt: The combined mega-prompt
        adw_id: Unique workflow ID
        mega_batch_num: Mega-batch number for output directory

    Returns:
        AgentPromptResponse with execution results
    """
    # Set up output directory
    agent_name = f"mega_batch_{mega_batch_num}"
    output_dir = PROJECT_ROOT / "agents" / adw_id / agent_name
    output_dir.mkdir(parents=True, exist_ok=True)
    output_file = str(output_dir / "cc_raw_output.jsonl")

    # Build request
    request = AgentPromptRequest(
        prompt=mega_prompt,
        adw_id=adw_id,
        agent_name=agent_name,
        model=model,  # Use provided model instead of hardcoded "sonnet"
        dangerously_skip_permissions=True,
        output_file=output_file,
        working_dir=str(PROJECT_ROOT),
    )

    # Execute with retry
    console.print(f"[cyan]Executing mega-batch {mega_batch_num} via Claude Code...[/cyan]")
    response = prompt_claude_code_with_retry(request, max_retries=3)

    return response


def parse_mega_response(response_text: str) -> Optional[Dict[str, Any]]:
    """
    Parse mega-response JSON, handling markdown code blocks.

    Args:
        response_text: Raw response text from Claude Code

    Returns:
        Parsed dict with mega_batch_results, or None if parsing fails
    """
    # Try parsing as direct JSON first
    try:
        data = json.loads(response_text)
        if "mega_batch_results" in data:
            return data
        # Handle single-batch response with batch_results
        if "batch_results" in data:
            return {"mega_batch_results": [data]}
    except json.JSONDecodeError:
        pass

    # Try extracting from markdown code blocks
    json_pattern = r"```(?:json)?\s*(\{[\s\S]*?\})\s*```"
    matches = re.findall(json_pattern, response_text)

    for match in matches:
        try:
            data = json.loads(match)
            if "mega_batch_results" in data:
                return data
            # Handle single-batch response with batch_results
            if "batch_results" in data:
                return {"mega_batch_results": [data]}
        except json.JSONDecodeError:
            continue

    # Try finding any JSON object with mega_batch_results
    json_obj_pattern = r"\{[\s\S]*?\"mega_batch_results\"[\s\S]*?\}"
    matches = re.findall(json_obj_pattern, response_text)

    for match in matches:
        try:
            # Need to properly balance braces
            brace_count = 0
            end_pos = 0
            for i, char in enumerate(match):
                if char == '{':
                    brace_count += 1
                elif char == '}':
                    brace_count -= 1
                    if brace_count == 0:
                        end_pos = i + 1
                        break

            if end_pos > 0:
                json_str = match[:end_pos]
                data = json.loads(json_str)
                if "mega_batch_results" in data:
                    return data
        except json.JSONDecodeError:
            continue

    # Try finding batch_results for single-batch case
    json_obj_pattern = r"\{[\s\S]*?\"batch_results\"[\s\S]*?\}"
    matches = re.findall(json_obj_pattern, response_text)

    for match in matches:
        try:
            # Need to properly balance braces
            brace_count = 0
            end_pos = 0
            for i, char in enumerate(match):
                if char == '{':
                    brace_count += 1
                elif char == '}':
                    brace_count -= 1
                    if brace_count == 0:
                        end_pos = i + 1
                        break

            if end_pos > 0:
                json_str = match[:end_pos]
                data = json.loads(json_str)
                if "batch_results" in data:
                    return {"mega_batch_results": [data]}
        except json.JSONDecodeError:
            continue

    return None


def split_and_save_validations(
    mega_results: Dict[str, Any],
    batch_files: List[Path],
    force: bool = False
) -> tuple[int, int]:
    """
    Split mega-results into individual validation files.

    Args:
        mega_results: Parsed mega-response with mega_batch_results
        batch_files: Original batch files for reference
        force: Whether to overwrite existing validation files

    Returns:
        Tuple of (successful_saves, skipped_saves)
    """
    VALIDATIONS_DIR.mkdir(parents=True, exist_ok=True)

    batch_results_map = {}
    for batch_result in mega_results.get("mega_batch_results", []):
        batch_num = batch_result.get("batch_number")
        if batch_num:
            batch_results_map[batch_num] = batch_result.get("batch_results", [])

    successful = 0
    skipped = 0

    for batch_file in batch_files:
        batch_num = extract_batch_number(batch_file)
        output_file = VALIDATIONS_DIR / f"pure_llm_batch_{batch_num:03d}.json"

        # Check if already exists
        if output_file.exists() and not force:
            console.print(f"[yellow]Skipping batch {batch_num}: validation file already exists[/yellow]")
            skipped += 1
            continue

        # Get results for this batch
        if batch_num not in batch_results_map:
            console.print(f"[yellow]Warning: No results found for batch {batch_num}[/yellow]")
            continue

        # Save validation file
        validation_data = {
            "batch_results": batch_results_map[batch_num]
        }

        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(validation_data, f, indent=2, ensure_ascii=False)

        console.print(f"[green]✓ Saved batch {batch_num} validation ({len(batch_results_map[batch_num])} products)[/green]")
        successful += 1

    return successful, skipped


def display_summary_table(
    total_batches: int,
    successful: int,
    failed: int,
    skipped: int,
    adw_id: str
):
    """Display summary table of processing results."""
    table = Table(title="Mega Batch Validator Summary")

    table.add_column("Metric", style="cyan")
    table.add_column("Value", style="magenta")

    table.add_row("Total Batches", str(total_batches))
    table.add_row("Successful", str(successful), style="green")
    table.add_row("Failed", str(failed), style="red")
    table.add_row("Skipped", str(skipped), style="yellow")
    table.add_row("Output Directory", str(VALIDATIONS_DIR))
    table.add_row("Agent Outputs", f"agents/{adw_id}/")

    console.print(table)


def main():
    """Main workflow."""
    parser = argparse.ArgumentParser(
        description="Automatically validate multiple pure LLM batch prompts",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Validate batches 1-12 in groups of 3 (default)
  uv run adws/adw_mega_batch_validator.py --start 1 --end 12

  # Validate batches 5-8 in groups of 2
  uv run adws/adw_mega_batch_validator.py --start 5 --end 8 --batch-size 2

  # Validate all available batches in groups of 4
  uv run adws/adw_mega_batch_validator.py --start 1 --end 50 --batch-size 4

Note:
  Recommended batch size is 2-4 batches per mega-batch.
  Larger batch sizes (5+) may cause Claude to refuse due to complexity.
        """
    )

    parser.add_argument(
        "--start",
        type=int,
        default=1,
        help="Starting batch number (default: 1)"
    )
    parser.add_argument(
        "--end",
        type=int,
        default=50,
        help="Ending batch number (default: 50)"
    )
    parser.add_argument(
        "--batch-size",
        type=int,
        default=3,
        help="Number of batches per mega-batch (default: 3, recommended: 2-4)"
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Overwrite existing validation files"
    )
    parser.add_argument(
        "--model",
        choices=["haiku", "sonnet", "opus"],
        default="haiku",
        help="Claude model to use for validation (default: haiku - 4x cheaper, 2x faster)"
    )

    args = parser.parse_args()

    # Validate arguments
    if args.start > args.end:
        console.print("[red]Error: --start must be <= --end[/red]")
        sys.exit(1)

    if args.batch_size < 1:
        console.print("[red]Error: --batch-size must be >= 1[/red]")
        sys.exit(1)

    # Generate unique ADW ID
    adw_id = generate_adw_id()

    # Display header
    console.print(Panel.fit(
        f"[bold cyan]Mega Batch Validator[/bold cyan]\n\n"
        f"Batch Range: {args.start}-{args.end}\n"
        f"Batch Size: {args.batch_size} batches per mega-batch\n"
        f"Model: {args.model}\n"
        f"ADW ID: {adw_id}",
        border_style="cyan"
    ))

    # Discover batch prompts
    console.print(f"\n[cyan]Discovering batch prompts in range {args.start}-{args.end}...[/cyan]")
    batch_files = discover_batch_prompts(args.start, args.end)

    if not batch_files:
        console.print("[red]Error: No batch prompts found in specified range[/red]")
        sys.exit(1)

    console.print(f"[green]Found {len(batch_files)} batch prompts[/green]")

    # Group into mega-batches
    mega_batches = group_batches(batch_files, args.batch_size)
    console.print(f"[cyan]Grouped into {len(mega_batches)} mega-batches[/cyan]\n")

    # Process each mega-batch
    total_batches = len(batch_files)
    successful_batches = 0
    failed_batches = 0
    skipped_batches = 0

    for mega_batch_num, mega_batch_group in enumerate(mega_batches, start=1):
        batch_nums = [extract_batch_number(f) for f in mega_batch_group]
        batch_range = f"{min(batch_nums)}-{max(batch_nums)}" if len(batch_nums) > 1 else str(batch_nums[0])

        console.print(f"\n[bold cyan]Processing Mega-Batch {mega_batch_num}/{len(mega_batches)}[/bold cyan]")
        console.print(f"[cyan]Batches: {batch_range} ({len(mega_batch_group)} batches)[/cyan]")

        try:
            # Build mega-prompt
            console.print("[cyan]Building mega-prompt...[/cyan]")
            mega_prompt = build_mega_prompt(mega_batch_group)

            # Execute via Agent
            response = execute_mega_prompt(mega_prompt, adw_id, mega_batch_num, model=args.model)

            if not response.success:
                console.print(f"[red]✗ Agent execution failed: {response.output}[/red]")
                failed_batches += len(mega_batch_group)

                # Save error log
                error_dir = PROJECT_ROOT / "agents" / adw_id / f"mega_batch_{mega_batch_num}"
                error_file = error_dir / "error.txt"
                with open(error_file, 'w') as f:
                    f.write(f"Execution failed\n\n")
                    f.write(f"Response:\n{response.output}\n\n")
                    f.write(f"Session ID: {response.session_id}\n")

                continue

            # Parse response
            console.print("[cyan]Parsing response JSON...[/cyan]")
            mega_results = parse_mega_response(response.output)

            if not mega_results:
                console.print("[red]✗ Failed to parse response as valid JSON[/red]")
                failed_batches += len(mega_batch_group)

                # Save error log with response
                error_dir = PROJECT_ROOT / "agents" / adw_id / f"mega_batch_{mega_batch_num}"
                error_file = error_dir / "error.txt"
                with open(error_file, 'w') as f:
                    f.write(f"JSON parsing failed\n\n")
                    f.write(f"Response preview (first 2000 chars):\n")
                    f.write(response.output[:2000])
                    f.write(f"\n\n... (see cc_raw_output.jsonl for full output)")

                continue

            # Split and save validations
            console.print("[cyan]Splitting and saving individual validation files...[/cyan]")
            saved, skipped = split_and_save_validations(mega_results, mega_batch_group, args.force)

            successful_batches += saved
            skipped_batches += skipped
            failed_batches += (len(mega_batch_group) - saved - skipped)

            console.print(f"[green]✓ Mega-batch {mega_batch_num} complete ({saved} saved, {skipped} skipped)[/green]")

        except Exception as e:
            console.print(f"[red]✗ Unexpected error: {str(e)}[/red]")
            failed_batches += len(mega_batch_group)

            # Save error log
            error_dir = PROJECT_ROOT / "agents" / adw_id / f"mega_batch_{mega_batch_num}"
            error_dir.mkdir(parents=True, exist_ok=True)
            error_file = error_dir / "error.txt"
            with open(error_file, 'w') as f:
                f.write(f"Exception occurred\n\n")
                f.write(f"Error: {str(e)}\n")
                import traceback
                f.write(f"\nTraceback:\n{traceback.format_exc()}")

    # Display final summary
    console.print("\n")
    display_summary_table(
        total_batches=total_batches,
        successful=successful_batches,
        failed=failed_batches,
        skipped=skipped_batches,
        adw_id=adw_id
    )

    # Exit code based on results
    if failed_batches > 0:
        console.print(f"\n[yellow]Warning: {failed_batches} batches failed to process[/yellow]")
        sys.exit(1)
    elif successful_batches == 0:
        console.print(f"\n[yellow]Warning: No batches were processed[/yellow]")
        sys.exit(1)
    else:
        console.print(f"\n[green]✓ All batches processed successfully![/green]")
        sys.exit(0)


if __name__ == "__main__":
    main()
