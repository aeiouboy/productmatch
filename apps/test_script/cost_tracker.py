#!/usr/bin/env python3
"""
OpenRouter API Cost Tracker

This script tracks and analyzes OpenRouter API usage and costs for the
product matching system. It provides detailed breakdowns and visualizations
of API consumption.

Author: Claude Code
Date: 2025-11-07
"""

import sys
import os
import json
import argparse
from typing import Dict, List, Optional
from datetime import datetime
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))


class CostTracker:
    """
    Track and analyze OpenRouter API costs for product matching.
    """

    # Pricing for Gemini models via OpenRouter (as of 2025)
    # Source: https://openrouter.ai/models
    PRICING = {
        'google/gemini-2.5-flash-lite': {
            'input': 0.075,   # per 1M tokens
            'output': 0.30,   # per 1M tokens
        },
        'google/gemini-flash-1.5-8b': {
            'input': 0.075,   # per 1M tokens
            'output': 0.30,   # per 1M tokens
        },
        'google/gemini-flash-1.5': {
            'input': 0.075,
            'output': 0.30,
        },
        'google/gemini-pro-1.5': {
            'input': 1.25,
            'output': 5.00,
        }
    }

    def __init__(self, usage_log_path: Optional[str] = None):
        """
        Initialize cost tracker.

        Args:
            usage_log_path: Path to usage log JSON file
        """
        self.usage_log_path = usage_log_path
        self.usage_data = None

        if usage_log_path and os.path.exists(usage_log_path):
            self.load_usage_log(usage_log_path)

    def load_usage_log(self, filepath: str):
        """
        Load usage log from JSON file.

        Args:
            filepath: Path to usage log file
        """
        with open(filepath, 'r', encoding='utf-8') as f:
            self.usage_data = json.load(f)
        print(f"Loaded usage log from: {filepath}")

    def calculate_cost(
        self,
        model: str,
        input_tokens: int,
        output_tokens: int
    ) -> Dict[str, float]:
        """
        Calculate cost for API request.

        Args:
            model: Model name
            input_tokens: Number of input tokens
            output_tokens: Number of output tokens

        Returns:
            Dict: Cost breakdown
        """
        if model not in self.PRICING:
            # Default to Gemini 2.5 Flash Lite pricing
            model = 'google/gemini-2.5-flash-lite'

        pricing = self.PRICING[model]

        input_cost = (input_tokens / 1_000_000) * pricing['input']
        output_cost = (output_tokens / 1_000_000) * pricing['output']
        total_cost = input_cost + output_cost

        return {
            'input_cost': input_cost,
            'output_cost': output_cost,
            'total_cost': total_cost,
            'input_tokens': input_tokens,
            'output_tokens': output_tokens,
            'model': model
        }

    def analyze_usage_log(self) -> Dict:
        """
        Analyze usage log and generate report.

        Returns:
            Dict: Analysis results
        """
        if not self.usage_data:
            raise ValueError("No usage data loaded. Call load_usage_log() first.")

        summary = self.usage_data.get('summary', {})
        requests = self.usage_data.get('requests', [])

        # Overall statistics
        analysis = {
            'summary': summary,
            'request_count': len(requests),
            'cost_by_model': {},
            'cost_over_time': [],
            'token_distribution': {
                'input': [],
                'output': []
            }
        }

        # Analyze by model
        model_stats = {}
        for req in requests:
            model = req.get('model', 'unknown')

            if model not in model_stats:
                model_stats[model] = {
                    'request_count': 0,
                    'input_tokens': 0,
                    'output_tokens': 0,
                    'total_cost': 0.0
                }

            model_stats[model]['request_count'] += 1
            model_stats[model]['input_tokens'] += req.get('input_tokens', 0)
            model_stats[model]['output_tokens'] += req.get('output_tokens', 0)
            model_stats[model]['total_cost'] += req.get('cost', 0.0)

            # Track token distribution
            analysis['token_distribution']['input'].append(req.get('input_tokens', 0))
            analysis['token_distribution']['output'].append(req.get('output_tokens', 0))

        analysis['cost_by_model'] = model_stats

        # Calculate percentiles
        if analysis['token_distribution']['input']:
            input_tokens = sorted(analysis['token_distribution']['input'])
            output_tokens = sorted(analysis['token_distribution']['output'])

            analysis['token_percentiles'] = {
                'input': {
                    'p50': input_tokens[len(input_tokens) // 2],
                    'p95': input_tokens[int(len(input_tokens) * 0.95)],
                    'p99': input_tokens[int(len(input_tokens) * 0.99)],
                    'min': min(input_tokens),
                    'max': max(input_tokens),
                    'avg': sum(input_tokens) / len(input_tokens)
                },
                'output': {
                    'p50': output_tokens[len(output_tokens) // 2],
                    'p95': output_tokens[int(len(output_tokens) * 0.95)],
                    'p99': output_tokens[int(len(output_tokens) * 0.99)],
                    'min': min(output_tokens),
                    'max': max(output_tokens),
                    'avg': sum(output_tokens) / len(output_tokens)
                }
            }

        return analysis

    def generate_report(self, analysis: Dict) -> str:
        """
        Generate human-readable cost report.

        Args:
            analysis: Analysis results from analyze_usage_log()

        Returns:
            str: Formatted report
        """
        lines = []
        lines.append("=" * 80)
        lines.append("OPENROUTER API COST ANALYSIS REPORT")
        lines.append("=" * 80)
        lines.append(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        lines.append("")

        # Summary
        summary = analysis.get('summary', {})
        lines.append("OVERALL SUMMARY")
        lines.append("-" * 80)
        lines.append(f"Total Requests: {summary.get('request_count', 0):,}")
        lines.append(f"Total Input Tokens: {summary.get('total_input_tokens', 0):,}")
        lines.append(f"Total Output Tokens: {summary.get('total_output_tokens', 0):,}")
        lines.append(f"Total Tokens: {summary.get('total_tokens', 0):,}")
        lines.append(f"Total Cost: ${summary.get('total_cost', 0.0):.4f}")
        lines.append(f"Average Cost per Request: ${summary.get('avg_cost_per_request', 0.0):.6f}")
        lines.append(f"Model: {summary.get('model', 'N/A')}")
        lines.append("")

        # Cost by model
        if analysis.get('cost_by_model'):
            lines.append("COST BY MODEL")
            lines.append("-" * 80)
            for model, stats in analysis['cost_by_model'].items():
                lines.append(f"\n{model}:")
                lines.append(f"  Requests: {stats['request_count']:,}")
                lines.append(f"  Input Tokens: {stats['input_tokens']:,}")
                lines.append(f"  Output Tokens: {stats['output_tokens']:,}")
                lines.append(f"  Total Cost: ${stats['total_cost']:.4f}")
                avg_cost = stats['total_cost'] / max(stats['request_count'], 1)
                lines.append(f"  Avg Cost/Request: ${avg_cost:.6f}")
            lines.append("")

        # Token distribution
        if 'token_percentiles' in analysis:
            lines.append("TOKEN DISTRIBUTION")
            lines.append("-" * 80)

            input_stats = analysis['token_percentiles']['input']
            lines.append("\nInput Tokens:")
            lines.append(f"  Min: {input_stats['min']:,}")
            lines.append(f"  Average: {input_stats['avg']:.0f}")
            lines.append(f"  Median (P50): {input_stats['p50']:,}")
            lines.append(f"  P95: {input_stats['p95']:,}")
            lines.append(f"  P99: {input_stats['p99']:,}")
            lines.append(f"  Max: {input_stats['max']:,}")

            output_stats = analysis['token_percentiles']['output']
            lines.append("\nOutput Tokens:")
            lines.append(f"  Min: {output_stats['min']:,}")
            lines.append(f"  Average: {output_stats['avg']:.0f}")
            lines.append(f"  Median (P50): {output_stats['p50']:,}")
            lines.append(f"  P95: {output_stats['p95']:,}")
            lines.append(f"  P99: {output_stats['p99']:,}")
            lines.append(f"  Max: {output_stats['max']:,}")
            lines.append("")

        # Cost projections
        lines.append("COST PROJECTIONS")
        lines.append("-" * 80)

        if analysis.get('request_count', 0) > 0:
            avg_cost = summary.get('total_cost', 0) / analysis['request_count']

            lines.append("\nProjected costs for different scale:")
            for scale in [100, 1000, 5000, 10000]:
                projected_cost = avg_cost * scale
                lines.append(f"  {scale:,} products: ${projected_cost:.2f}")
        lines.append("")

        # Pricing reference
        lines.append("PRICING REFERENCE (OpenRouter)")
        lines.append("-" * 80)
        for model, pricing in self.PRICING.items():
            lines.append(f"\n{model}:")
            lines.append(f"  Input: ${pricing['input']:.3f} per 1M tokens")
            lines.append(f"  Output: ${pricing['output']:.3f} per 1M tokens")
        lines.append("")

        lines.append("=" * 80)
        lines.append("End of Report")
        lines.append("=" * 80)

        return "\n".join(lines)

    def export_analysis(self, analysis: Dict, output_path: str):
        """
        Export analysis to JSON file.

        Args:
            analysis: Analysis results
            output_path: Path to save JSON file
        """
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(analysis, f, indent=2, ensure_ascii=False)
        print(f"Analysis exported to: {output_path}")


def estimate_cost(
    num_products: int,
    avg_candidates_per_product: int = 10,
    avg_input_tokens: int = 500,
    avg_output_tokens: int = 150,
    model: str = 'google/gemini-2.5-flash-lite'
) -> Dict:
    """
    Estimate cost for matching run.

    Args:
        num_products: Number of products to match
        avg_candidates_per_product: Average candidates scored by LLM per product
        avg_input_tokens: Average input tokens per request
        avg_output_tokens: Average output tokens per request
        model: Model to use

    Returns:
        Dict: Cost estimate
    """
    tracker = CostTracker()

    # Estimate API calls needed
    # With hybrid approach, not all products need LLM (high-confidence fuzzy matches skip LLM)
    # Assume 50% of products need LLM scoring
    llm_calls = int(num_products * 0.5)

    # Calculate cost per call
    cost_per_call = tracker.calculate_cost(model, avg_input_tokens, avg_output_tokens)

    total_cost = cost_per_call['total_cost'] * llm_calls
    total_input_tokens = avg_input_tokens * llm_calls
    total_output_tokens = avg_output_tokens * llm_calls

    return {
        'num_products': num_products,
        'estimated_llm_calls': llm_calls,
        'avg_input_tokens': avg_input_tokens,
        'avg_output_tokens': avg_output_tokens,
        'total_input_tokens': total_input_tokens,
        'total_output_tokens': total_output_tokens,
        'cost_per_call': cost_per_call['total_cost'],
        'total_cost': total_cost,
        'model': model
    }


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description='Track and analyze OpenRouter API costs for product matching'
    )

    parser.add_argument(
        '--log',
        type=str,
        help='Path to usage log JSON file'
    )

    parser.add_argument(
        '--estimate',
        type=int,
        metavar='N',
        help='Estimate cost for N products'
    )

    parser.add_argument(
        '--output',
        type=str,
        help='Output path for report (default: stdout)'
    )

    parser.add_argument(
        '--export-analysis',
        type=str,
        help='Export detailed analysis to JSON file'
    )

    args = parser.parse_args()

    if args.estimate:
        # Cost estimation mode
        print("=" * 80)
        print("COST ESTIMATION")
        print("=" * 80)

        estimate = estimate_cost(args.estimate)

        print(f"\nEstimated cost for {estimate['num_products']:,} products:")
        print(f"  Estimated LLM calls: {estimate['estimated_llm_calls']:,} (50% of products)")
        print(f"  Avg tokens per call: {estimate['avg_input_tokens'] + estimate['avg_output_tokens']:,}")
        print(f"  Total input tokens: {estimate['total_input_tokens']:,}")
        print(f"  Total output tokens: {estimate['total_output_tokens']:,}")
        print(f"  Cost per call: ${estimate['cost_per_call']:.6f}")
        print(f"  TOTAL COST: ${estimate['total_cost']:.4f}")
        print(f"  Model: {estimate['model']}")
        print("\nNote: This is an estimate. Actual costs depend on:")
        print("  - Fuzzy pre-filter effectiveness (fewer LLM calls = lower cost)")
        print("  - Cache hit rate (cached calls are free)")
        print("  - Actual token usage per request")
        print("=" * 80)

    elif args.log:
        # Analysis mode
        tracker = CostTracker(args.log)
        analysis = tracker.analyze_usage_log()
        report = tracker.generate_report(analysis)

        if args.output:
            with open(args.output, 'w', encoding='utf-8') as f:
                f.write(report)
            print(f"Report saved to: {args.output}")
        else:
            print(report)

        if args.export_analysis:
            tracker.export_analysis(analysis, args.export_analysis)

    else:
        parser.print_help()
        print("\nExamples:")
        print("  # Estimate cost for 1000 products")
        print("  python cost_tracker.py --estimate 1000")
        print()
        print("  # Analyze existing usage log")
        print("  python cost_tracker.py --log apps/output/usage_log.json")
        print()
        print("  # Save report to file")
        print("  python cost_tracker.py --log apps/output/usage_log.json --output cost_report.txt")


if __name__ == '__main__':
    main()
