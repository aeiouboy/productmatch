# Agent Layer Primitives

## Value Proposition

This codebase showcases the fundamental building blocks of agentic coding - a new paradigm where we template our engineering and teach agents how to operate our codebases instead of directly modifying them ourselves. Here, we can scale compute to scale our impact.

The Agentic Layer wraps your Application Layer, providing a programmatic interface for AI-driven development workflows.

## Two Approaches to the Agentic Layer

### 1. Minimum Viable Agentic Layer

The simplest implementation to get started with agentic coding:

```
specs/                          # Plans for agents to follow
├── *.md                        # Implementation specifications

.claude/commands/               # Agentic prompts
├── chore.md                    # Planning template
├── implement.md                # Implementation template
└── *.md                        # Other slash commands

adws/                           # AI Developer Workflows
├── adw_modules/
│   └── agent.py                # Core agent execution
└── adw_*.py                    # Top-level workflow scripts (uv single-file)
```

**Key Components:**
- **Plans** (`specs/`): Structured specifications that guide agent actions
- **Prompts** (`.claude/commands/`): Reusable templates for agent interactions
- **Workflows** (`adws/`): Executable scripts that orchestrate agents

### 2. Scaled Agentic Layer

A fully-featured implementation for production-grade agentic development:

```
specs/                          # Plans and specifications
├── issue-*.md                  # Issue-based specs
└── deep_specs/                 # Complex architectural specs

.claude/                        # Agent configuration
├── commands/                   # Agentic prompts
│   ├── bug.md
│   ├── chore.md
│   ├── feature.md
│   ├── test.md
│   ├── e2e/                    # End-to-end test templates
│   │   └── test_*.md
│   └── *.md                    # Domain-specific templates
├── hooks/                      # Event-driven automation
│   ├── pre_tool_use.py
│   ├── post_tool_use.py
│   └── utils/                  # Hook utilities
└── settings.json               # Agent configuration

adws/                           # AI Developer Workflows
├── adw_modules/                # Core logic modules
│   ├── agent.py                # Agent execution
│   ├── data_types.py           # Type definitions
│   ├── git_ops.py              # Git operations
│   ├── github.py               # GitHub integration
│   ├── state.py                # State management
│   └── workflow_ops.py         # Workflow orchestration
├── adw_triggers/               # Workflow triggers
│   ├── trigger_webhook.py      # Webhook-based triggers
│   ├── trigger_cron.py         # Scheduled triggers
│   └── adw_trigger_*.py        # Custom triggers
├── adw_tests/                  # Testing suite
│   ├── test_agents.py
│   └── test_*.py
├── adw_data/                   # Agent database
│   ├── agents.db
│   └── backups/
├── adw_*_iso.py                # Isolated workflows
├── adw_sdlc_*.py               # Full SDLC workflows
└── README.md                   # ADW documentation

agents/                         # Agent output & observability
├── {adw_id}/                   # Per-workflow outputs
│   ├── {agent_name}/           # Per-agent artifacts
│   └── adw_state.json          # Workflow state

ai_docs/                        # AI-generated documentation
├── *.md                        # Generated docs

app_docs/                       # Application documentation
├── feature-*.md                # Feature documentation
└── assets/                     # Supporting materials

trees/                          # Agent worktrees (isolation)
└── {branch_name}/              # Isolated work environments

.mcp.json                       # MCP configuration
```

**Advanced Components:**
- **Types** (`adw_modules/data_types.py`): Strong typing for agent interactions
- **Triggers** (`adw_triggers/`): Multiple invocation patterns (manual, cron, webhooks)
- **Testing** (`adw_tests/`): Validate agent behavior
- **Observability** (`agents/`): Comprehensive logging and debugging
- **Isolation** (`trees/`): Dedicated worktrees for safe agent operations
- **Hooks** (`.claude/hooks/`): Event-driven automation and guardrails

## Flexibility Note

This is just *one way* to organize the agentic layer. The key principle is creating a structured environment where:
- Engineering patterns are templated and reusable
- Agents have clear instructions on how to operate the codebase
- Workflows are composable and scalable
- Output is observable and debuggable

Feel free to adapt this structure to your specific needs and workflows.

## Current Project Structure

This project implements a product matching system for Thai retail comparison, demonstrating the agentic layer primitives in action.

### Agentic Layer

```
.claude/
├── commands/
│   ├── chore.md              # Planning template
│   ├── feature.md            # Feature development template
│   ├── implement.md          # Implementation template
│   ├── prime.md              # Context priming template
│   └── start.md              # Session starter template
└── settings.local.json       # Local agent configuration

adws/                         # AI Developer Workflows
├── adw_modules/
│   ├── agent.py              # Core agent execution (subprocess)
│   └── agent_sdk.py          # SDK-based agent execution
├── adw_prompt.py             # Direct prompt execution
├── adw_slash_command.py      # Slash command execution
├── adw_chore_implement.py    # Two-phase workflow
├── adw_sdk_prompt.py         # SDK prompt execution
└── README.md                 # ADW documentation

specs/                        # Implementation plans
├── chore-001-product-matching-script.md
├── chore-015f91fb-optimize-product-matching.md
├── chore-3be80be8-test-product-matching-validation.md
├── chore-43665b96-generate-html-report.md
├── chore-8e29abbe-product-match-comparison.md
├── chore-978d5668-llm-api-research-optimization.md
├── chore-b3aa6a18-workflow-execution-script.md
└── chore-ba5f2068-enable-parallel-processing.md

agents/                       # Agent execution outputs
├── {adw_id}/                 # Per-workflow execution
│   ├── planner/              # Planning phase outputs
│   ├── builder/              # Building phase outputs
│   ├── executor/             # Execution outputs
│   └── oneoff/               # One-off task outputs

scripts/                      # Utility scripts
```

### Application Layer

```
apps/                         # Product Matching Application
├── product_matcher.py        # Main matching engine
├── matching_config.py        # Configuration & weights
│
├── product_master/           # Retailer product catalogs
│   ├── thaiwatsadu_products.json    # 5,179 products
│   ├── homepro_products.json        # 3,743 products
│   ├── dohome_products.json         # 1,441 products
│   ├── boonthavorn_products.json    # 244 products
│   ├── globalhouse_products.json    # 264 products
│   └── megahome_products.json       # 136 products
│
├── output/                   # Generated results
│   ├── product_matches.json
│   ├── price_comparison_report.json
│   └── comparison_report.json
│
├── report/                   # Report generation
│   └── generate_html_report.py
│
├── test_script/              # Testing utilities
│   ├── test_matcher.py
│   ├── compare_matches.py
│   └── COMPARISON_UPDATES.md
│
├── test_awnser/              # Test data
│   └── test_awnser.json
│
└── docs/
    └── README_PRODUCT_MATCHER.md    # Application documentation
```

### Configuration Files

```
.env.sample                   # Environment variable template
.gitignore                    # Git ignore rules
.mcp.json                     # Model Context Protocol config
```

### Application Overview

The application is a **Product Matching & Price Comparison System** that:
- Compares Thai Watsadu products against 5 major competitors
- Uses weighted fuzzy matching with configurable thresholds
- Analyzes price differences across retailers
- Generates detailed JSON and text reports
- Supports Thai language (UTF-8) product matching

## 12 Leverage Points of Agentic Coding

### In Agent (Core Four)

1. Context
2. Model
3. Prompt
4. Tools

### Through Agent

5. Standard Output
6. Types
7. Docs
8. Tests
9. Architecture
10. Plans
11. Templates
12. AI Developer Workflows

