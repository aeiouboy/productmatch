# Project Structure Guide

## Overview

This document defines the standard project structure for the Product Match system. All agents, scripts, tests, and documentation MUST follow this structure to ensure consistency and maintainability.

## Directory Structure

```
productmatch/
│
├── .claude/                      # Agent configuration
│   ├── commands/                 # Slash commands for agents
│   │   ├── chore.md             # Planning template
│   │   ├── implement.md         # Implementation template
│   │   ├── feature.md           # Feature development
│   │   ├── prime.md             # Context priming
│   │   └── start.md             # Session starter
│   ├── hooks/                   # Event-driven automation (future)
│   └── settings.local.json      # Local agent settings
│
├── adws/                        # AI Developer Workflows (Agentic Layer)
│   ├── adw_modules/             # Core workflow modules
│   │   ├── agent.py            # Subprocess-based agent execution
│   │   ├── agent_sdk.py        # SDK-based agent execution
│   │   └── __init__.py
│   ├── adw_*.py                # Workflow scripts (uv single-file)
│   └── README.md               # ADW documentation
│
├── apps/                        # Application Layer (Core Business Logic)
│   ├── product_master/         # Product data catalogs
│   │   └── *.json             # Retailer product databases
│   ├── output/                 # Generated match results
│   ├── report/                 # Report generation scripts
│   ├── test_script/           # Application testing utilities
│   ├── test_awnser/           # Test validation data
│   ├── docs/                   # Application-specific docs
│   └── *.py                    # Core application modules
│
├── scripts/                     # Utility & automation scripts
│   ├── run_*.sh               # Execution scripts
│   ├── setup_*.sh             # Setup & initialization
│   └── utils/                  # Script utilities (future)
│
├── tests/                       # Test suite (Standard Python tests)
│   ├── unit/                   # Unit tests
│   ├── integration/            # Integration tests
│   ├── e2e/                    # End-to-end tests
│   ├── fixtures/               # Test fixtures & data
│   ├── conftest.py            # Pytest configuration
│   └── README.md              # Testing documentation
│
├── docs/                        # Project documentation
│   ├── PROJECT_STRUCTURE.md   # This file
│   ├── STRUCTURE_GUIDELINES.md # Development guidelines
│   ├── templates/              # Document templates
│   │   ├── SCRIPT_TEMPLATE.md
│   │   ├── TEST_TEMPLATE.md
│   │   └── DOC_TEMPLATE.md
│   └── *.md                    # Other documentation
│
├── specs/                       # Implementation specifications
│   ├── chore-*.md              # Chore specifications
│   ├── feature-*.md            # Feature specifications
│   └── deep_specs/             # Complex architectural specs (future)
│
├── agents/                      # Agent execution outputs (observability)
│   └── {adw_id}/               # Per-workflow execution artifacts
│       ├── planner/            # Planning phase
│       ├── builder/            # Building phase
│       ├── executor/           # Execution phase
│       └── oneoff/             # One-off tasks
│
├── .env.sample                  # Environment variable template
├── .gitignore                   # Git ignore rules
├── .mcp.json                    # Model Context Protocol config
├── requirements.txt             # Python dependencies
├── CLAUDE.md                    # Claude Code instructions
└── README.md                    # Project overview
```

## Layer Definitions

### 1. Agentic Layer (`adws/`, `.claude/`, `specs/`, `agents/`)

**Purpose:** AI-driven development workflows and agent orchestration

**Components:**
- **Workflows** (`adws/`): Executable scripts that orchestrate agents
- **Prompts** (`.claude/commands/`): Reusable agent templates
- **Plans** (`specs/`): Structured specifications for agents
- **Outputs** (`agents/`): Agent execution artifacts and logs

**Rules:**
- All workflow scripts MUST use `adw_` prefix
- Workflows MUST be self-contained (uv single-file scripts)
- Agent outputs MUST be organized by workflow ID
- Slash commands MUST follow markdown template format

### 2. Application Layer (`apps/`)

**Purpose:** Core business logic and domain-specific functionality

**Components:**
- **Core Modules**: Product matching, LLM integration, configuration
- **Data**: Product catalogs, test data, match results
- **Reports**: HTML/JSON report generation
- **Testing**: Application-specific test scripts

**Rules:**
- All application code goes in `apps/`
- Application docs go in `apps/docs/`
- Output data goes in `apps/output/`
- No direct AI workflow code in this layer

### 3. Testing Layer (`tests/`)

**Purpose:** Comprehensive test coverage following Python testing standards

**Structure:**
```
tests/
├── unit/              # Fast, isolated tests
├── integration/       # Multi-component tests
├── e2e/              # Full workflow tests
├── fixtures/         # Shared test data
└── conftest.py       # Pytest configuration
```

**Rules:**
- All tests use `pytest` framework
- Test files MUST use `test_*.py` naming
- Each test MUST have docstrings explaining purpose
- Fixtures MUST be reusable and well-documented

### 4. Scripts Layer (`scripts/`)

**Purpose:** Automation, setup, and utility scripts

**Types:**
- **Execution**: `run_*.sh` - Run workflows, tests, applications
- **Setup**: `setup_*.sh` - Environment setup, initialization
- **Utilities**: Helper scripts for development

**Rules:**
- All shell scripts MUST be executable (`chmod +x`)
- Scripts MUST include usage documentation in header
- Complex scripts MUST have companion markdown docs
- Scripts MUST handle errors gracefully

### 5. Documentation Layer (`docs/`)

**Purpose:** Project-wide documentation and templates

**Organization:**
- **Guides**: How-to and reference documentation
- **Templates**: Standard templates for scripts, tests, docs
- **Reports**: Implementation and analysis reports
- **Architecture**: System design and decision records

**Rules:**
- All docs MUST use Markdown format
- Technical docs MUST include code examples
- Implementation reports MUST go in `docs/`
- Application-specific docs go in `apps/docs/`

## File Naming Conventions

### Python Files
- **Modules**: `lowercase_with_underscores.py`
- **Tests**: `test_feature_name.py`
- **Workflows**: `adw_workflow_name.py`
- **Classes**: Use PascalCase in code

### Shell Scripts
- **Executable**: `run_action.sh`, `setup_component.sh`
- MUST be executable: `chmod +x script.sh`

### Documentation
- **Guides**: `UPPERCASE_TITLE.md`
- **Specs**: `chore-{id}-description.md`, `feature-{id}-description.md`
- **Reports**: `DESCRIPTIVE_NAME_REPORT.md`

### Data Files
- **JSON**: `descriptive_name.json`
- **Config**: `.env`, `.json`, `.yaml`

## Directory Creation Standards

### When Creating New Directories

1. **Always include `__init__.py` for Python packages**
```bash
mkdir -p new_module
touch new_module/__init__.py
```

2. **Create with README.md for documentation**
```bash
mkdir -p new_feature
echo "# New Feature" > new_feature/README.md
```

3. **Establish clear ownership**
- Application code → `apps/`
- Tests → `tests/`
- Workflows → `adws/`
- Scripts → `scripts/`
- Docs → `docs/`

## Quick Reference

### Where to put new files?

| Type | Location | Example |
|------|----------|---------|
| Core business logic | `apps/` | `apps/product_matcher.py` |
| Agent workflow | `adws/` | `adws/adw_chore_implement.py` |
| Unit test | `tests/unit/` | `tests/unit/test_matcher.py` |
| Integration test | `tests/integration/` | `tests/integration/test_workflow.py` |
| Automation script | `scripts/` | `scripts/run_tests.sh` |
| Documentation | `docs/` | `docs/API_GUIDE.md` |
| Implementation spec | `specs/` | `specs/chore-001-feature.md` |
| Test data | `tests/fixtures/` | `tests/fixtures/sample_data.json` |
| Report output | `apps/output/` | `apps/output/matches.json` |
| Implementation report | `docs/` | `docs/FEATURE_IMPLEMENTATION_REPORT.md` |

## Maintenance

This structure should be reviewed and updated as the project evolves. When adding new components:

1. Update this document with new directories/conventions
2. Update `STRUCTURE_GUIDELINES.md` with development rules
3. Create templates for new file types
4. Document in relevant README files

## See Also

- [Structure Guidelines](STRUCTURE_GUIDELINES.md) - Development rules and best practices
- [Testing Guide](../tests/README.md) - Testing standards and practices
- [ADW Documentation](../adws/README.md) - AI workflow documentation
