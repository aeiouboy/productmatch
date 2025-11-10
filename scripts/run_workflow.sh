#!/bin/bash

################################################################################
# Product Matching Workflow Execution Script
################################################################################
# Description:
#   Orchestrates the complete product matching workflow in sequence:
#   1. Product Matching - Generate product matches using one of 3 modes:
#      - Mode 1: Fuzzy Matching (baseline, no DB required)
#      - Mode 2: Hybrid (Vector + Fuzzy via Supabase)
#      - Mode 3: Hybrid + LLM Validation (most accurate)
#   2. Match Validation (compare_matches.py) - Validate against ground truth
#   3. Per-Retailer F1 Analysis (retailer_pattern_analysis.py) - Measure retailer-specific performance
#   4. HTML Report Generation (generate_html_report.py) - Create visual report
#
# Usage:
#   ./scripts/run_workflow.sh [OPTIONS]
#
# Matching Modes:
#   fuzzy       - Traditional fuzzy matching (F1: ~24%, fast, no DB)
#   hybrid      - Vector + Fuzzy matching (F1: ~45-50%, requires Supabase)
#   hybrid-llm  - Vector + Fuzzy + LLM (F1: ~50-55%, requires Supabase + API)
#
# Options:
#   --verbose, -v           Enable verbose output for all steps
#   --threshold, -t VALUE   Set confidence threshold (0.0-1.0) for fuzzy mode
#   --retailers, -r LIST    Comma-separated list of retailers to process
#   --mode MODE             Matching mode: fuzzy (default), hybrid, hybrid-llm
#   --product-key KEY       Test single product only (for debugging)
#   --multimodal            Enable multi-modal (text + image) matching
#   --text-weight VALUE     Text weight for multi-modal (default: 0.6)
#   --image-weight VALUE    Image weight for multi-modal (default: 0.4)
#   --min-confidence VALUE  Minimum confidence threshold 0-100 (default: 50)
#   --max-cost VALUE        Maximum LLM cost in USD (default: 10.0)
#   --max-products VALUE    Limit number of products to process (for testing)
#   --resume                Resume from previous checkpoint (hybrid modes only)
#   --clean-output          Remove old output files before running
#   --help, -h              Display this help message
#
# Exit Codes:
#   0 - Success
#   1 - Error during execution
#
################################################################################

# Bash strict mode - exit on error, undefined variables, and pipeline failures
set -e
set -u
set -o pipefail

################################################################################
# Color Codes for Terminal Output
################################################################################
readonly COLOR_RESET='\033[0m'
readonly COLOR_RED='\033[0;31m'
readonly COLOR_GREEN='\033[0;32m'
readonly COLOR_YELLOW='\033[1;33m'
readonly COLOR_BLUE='\033[0;34m'
readonly COLOR_CYAN='\033[0;36m'
readonly COLOR_BOLD='\033[1m'

################################################################################
# Configuration Variables
################################################################################
# Script paths
readonly MATCHER_SCRIPT="apps/product_matcher.py"
readonly LLM_MATCHER_SCRIPT="apps/llm_product_matcher.py"
readonly HYBRID_MATCHER_SCRIPT="apps/database/hybrid_matcher.py"
readonly BATCH_HYBRID_MATCHER_SCRIPT="apps/database/batch_hybrid_matcher.py"
readonly VECTOR_SEARCH_SCRIPT="apps/database/vector_search.py"
readonly SUPABASE_CLIENT_SCRIPT="apps/database/supabase_client.py"
readonly COMPARE_SCRIPT="apps/test_script/compare_matches.py"
readonly REPORT_SCRIPT="apps/report/generate_html_report.py"

# Output paths (will be adjusted based on matching mode)
MATCHES_OUTPUT="apps/output/product_matches.json"
COMPARISON_OUTPUT="apps/output/comparison_report.json"
COMPARISON_SUMMARY="apps/output/comparison_summary.txt"
readonly HTML_REPORT="apps/output/product_comparison_report.html"

# Input data files
readonly THAIWATSADU_DATA="apps/product_master/thaiwatsadu_products.json"
readonly TEST_ANSWER_DATA="apps/test_awnser/test_awnser_supabase.json"

# Command-line options
VERBOSE_FLAG=""
THRESHOLD_FLAG=""
RETAILERS_FLAG=""
MATCHING_MODE="fuzzy"
PRODUCT_KEY=""
MULTIMODAL_FLAG=""
TEXT_WEIGHT=""
IMAGE_WEIGHT=""
MIN_CONFIDENCE=""
MAX_COST=""
MAX_PRODUCTS_FLAG=""
MAX_PRODUCTS=""
LIMIT_PER_PRODUCT=""
RESUME_FLAG=""
CLEAN_OUTPUT=false

# Legacy LLM matcher options (for backward compatibility)
LLM_MODEL=""
CACHE_FLAG=""
USE_IMAGES_FLAG=""
IMAGE_UNCERTAINTY_FLAG=""

# Timing
START_TIME=$(date +%s)

################################################################################
# Helper Functions
################################################################################

print_header() {
    local message="$1"
    echo -e "\n${COLOR_BOLD}${COLOR_CYAN}========================================${COLOR_RESET}"
    echo -e "${COLOR_BOLD}${COLOR_CYAN}${message}${COLOR_RESET}"
    echo -e "${COLOR_BOLD}${COLOR_CYAN}========================================${COLOR_RESET}\n"
}

print_success() {
    local message="$1"
    echo -e "${COLOR_GREEN}✓ ${message}${COLOR_RESET}"
}

print_error() {
    local message="$1"
    echo -e "${COLOR_RED}✗ ERROR: ${message}${COLOR_RESET}" >&2
}

print_info() {
    local message="$1"
    echo -e "${COLOR_BLUE}ℹ ${message}${COLOR_RESET}"
}

print_warning() {
    local message="$1"
    echo -e "${COLOR_YELLOW}⚠ ${message}${COLOR_RESET}"
}

check_file_exists() {
    local file="$1"
    local description="$2"
    if [[ ! -f "$file" ]]; then
        print_error "${description} not found: ${file}"
        exit 1
    fi
}

cleanup_on_error() {
    print_error "Workflow failed. Check the error messages above."
    exit 1
}

get_file_size() {
    local file="$1"
    if [[ -f "$file" ]]; then
        if [[ "$OSTYPE" == "darwin"* ]]; then
            stat -f%z "$file" 2>/dev/null || echo "0"
        else
            stat -c%s "$file" 2>/dev/null || echo "0"
        fi
    else
        echo "0"
    fi
}

format_size() {
    local size="$1"
    if [[ "$size" -ge 1048576 ]]; then
        echo "$((size / 1048576)) MB"
    elif [[ "$size" -ge 1024 ]]; then
        echo "$((size / 1024)) KB"
    else
        echo "${size} bytes"
    fi
}

load_env_file() {
    local env_file=".env"

    if [[ ! -f "$env_file" ]]; then
        print_warning ".env file not found. Using environment variables from shell."
        print_info "To use .env file: cp .env.sample .env (and fill in values)"
        return 0
    fi

    if [[ -n "$VERBOSE_FLAG" ]]; then
        print_info "Loading environment variables from ${env_file}"
    fi

    # Export all variables from .env file
    # Using set -a to automatically export all variables
    set -a
    source "$env_file"
    set +a

    if [[ -n "$VERBOSE_FLAG" ]]; then
        print_success "Environment variables loaded from ${env_file}"
    fi
}

show_help() {
    cat << EOF
Product Matching Workflow Execution Script

USAGE:
    ./scripts/run_workflow.sh [OPTIONS]

OPTIONS:
    --verbose, -v             Enable verbose output for all steps
    --mode, -m MODE           Matching mode: fuzzy (default), hybrid, hybrid-llm
    --threshold, -t VALUE     Confidence threshold (0.0-1.0) for fuzzy mode
    --min-confidence VALUE    Min confidence threshold (0-100) for hybrid modes
    --retailers, -r LIST      Comma-separated list of retailers to process
    --product-key KEY         Test single product only (for debugging)
    --multimodal              Enable multi-modal (text + image) matching
    --text-weight VALUE       Text weight for multi-modal (default: 0.6)
    --image-weight VALUE      Image weight for multi-modal (default: 0.4)
    --max-cost VALUE          Maximum LLM cost in USD (default: 10.0)
    --max-products VALUE      Limit number of products to process (for testing)
    --resume                  Resume from previous checkpoint (hybrid modes only)
    --clean-output            Remove old output files before running
    --help, -h                Display this help message

DESCRIPTION:
    Orchestrates the complete product matching workflow in sequence:
    1. Product Matching - Generate matches using one of 3 modes
    2. Match Validation - Validate against ground truth
    3. Per-Retailer F1 Analysis - Measure retailer-specific performance
    4. HTML Report Generation - Create visual report

MATCHING MODES:
    fuzzy      - Traditional fuzzy matching (F1: ~24%, fast, no DB required)
                 Uses text similarity only. Good baseline, works offline.

    hybrid     - Vector + Fuzzy matching (F1: ~45-50%, requires Supabase)
                 Combines semantic embeddings with text similarity.
                 20-100x faster than fuzzy-only. Requires database setup.

    hybrid-llm - Vector + Fuzzy + LLM (F1: ~50-55%, requires Supabase + API)
                 Adds LLM validation for uncertain matches (50-80% confidence).
                 Most accurate but has API costs (~\$0.01-0.05 per product).

REQUIREMENTS BY MODE:
    fuzzy:      Python 3, product JSON files only
    hybrid:     + Supabase database with embeddings
    hybrid-llm: + OpenRouter API key (OPENROUTER_API_KEY env var)

RESUME FEATURE (HYBRID MODES):
    The hybrid matcher automatically saves checkpoints during batch processing.
    If interrupted (Ctrl+C, error, timeout), use --resume to continue where it
    left off. Checkpoints are saved every 10 products by default.

    Example workflow:
      1. Start: ./scripts/run_workflow.sh --mode hybrid-llm --verbose
      2. Interrupt (Ctrl+C) after processing 50 products
      3. Resume: ./scripts/run_workflow.sh --mode hybrid-llm --resume --verbose
      4. Continues from product 51 onwards

EXIT CODES:
    0 - Success
    1 - Error during execution

EXAMPLES:
    # Mode 1: Fuzzy matching (baseline)
    ./scripts/run_workflow.sh --mode fuzzy --threshold 70 --verbose

    # Mode 2: Hybrid matching (vector + fuzzy)
    ./scripts/run_workflow.sh --mode hybrid --verbose

    # Mode 3: Hybrid with LLM validation
    ./scripts/run_workflow.sh --mode hybrid-llm --max-cost 5.0 --verbose

    # Multi-modal matching (text + image embeddings)
    ./scripts/run_workflow.sh --mode hybrid --multimodal --verbose

    # Custom multi-modal weights (favor text over images)
    ./scripts/run_workflow.sh --mode hybrid --multimodal \\
      --text-weight 0.7 --image-weight 0.3 --verbose

    # Test single product for debugging
    ./scripts/run_workflow.sh --mode hybrid --product-key "thaiwatsadu_12345" --verbose

    # Test with limited products before full run
    ./scripts/run_workflow.sh --mode hybrid-llm --max-products 10 --verbose

    # Resume from checkpoint (if interrupted)
    ./scripts/run_workflow.sh --mode hybrid-llm --resume --verbose

    # Clean old outputs before running
    ./scripts/run_workflow.sh --mode hybrid --clean-output --verbose

    # Specific retailers only
    ./scripts/run_workflow.sh --mode hybrid --retailers homepro,dohome --verbose

    # Backward compatible (defaults to fuzzy)
    ./scripts/run_workflow.sh --threshold 70

PERFORMANCE COMPARISON:
    Mode         | F1-Score | Speed/Product | Cost      | Setup
    -------------|----------|---------------|-----------|-------------
    fuzzy        | ~24%     | 2-5s          | \$0       | Easy
    hybrid       | ~45-50%  | 50-200ms      | \$0       | Medium
    hybrid-llm   | ~50-55%  | 500-2000ms    | \$0.01-05 | Medium

CONFIGURATION:
    Hybrid mode settings are in: apps/database/database_config.py
    - HYBRID_VECTOR_WEIGHT = 0.4 (vector similarity weight)
    - HYBRID_FUZZY_WEIGHT = 0.4  (fuzzy matching weight)
    - HYBRID_LLM_WEIGHT = 0.2    (LLM validation weight)
    - MINIMUM_CONFIDENCE_THRESHOLD = 50.0
    - VECTOR_SIMILARITY_THRESHOLD = 0.7

TROUBLESHOOTING:
    Missing Supabase env vars:
        Set NEXT_PUBLIC_SUPABASE_URL and NEXT_PUBLIC_SUPABASE_ANON_KEY
        See: apps/docs/SUPABASE_SETUP.md

    Missing OpenRouter API key:
        Set OPENROUTER_API_KEY environment variable
        Get key from: https://openrouter.ai/keys

    Low image embedding coverage:
        Run: python3 apps/database/product_ingestion.py --verbose

EOF
    exit 0
}

################################################################################
# Parse Command-Line Arguments
################################################################################

parse_arguments() {
    while [[ $# -gt 0 ]]; do
        case $1 in
            -v|--verbose)
                VERBOSE_FLAG="--verbose"
                shift
                ;;
            -t|--threshold)
                if [[ -z "${2:-}" ]]; then
                    print_error "Option --threshold requires a value"
                    exit 1
                fi
                THRESHOLD_FLAG="--threshold $2"
                shift 2
                ;;
            -r|--retailers)
                if [[ -z "${2:-}" ]]; then
                    print_error "Option --retailers requires a value"
                    exit 1
                fi
                RETAILERS_FLAG="--retailers $2"
                shift 2
                ;;
            -m|--mode)
                if [[ -z "${2:-}" ]]; then
                    print_error "Option --mode requires a value"
                    exit 1
                fi
                if [[ ! "$2" =~ ^(fuzzy|hybrid|hybrid-llm|llm)$ ]]; then
                    print_error "Invalid mode: $2. Must be 'fuzzy', 'hybrid', or 'hybrid-llm'"
                    exit 1
                fi
                MATCHING_MODE="$2"
                shift 2
                ;;
            --product-key)
                if [[ -z "${2:-}" ]]; then
                    print_error "Option --product-key requires a value"
                    exit 1
                fi
                PRODUCT_KEY="$2"
                shift 2
                ;;
            --multimodal)
                MULTIMODAL_FLAG="--multimodal"
                shift
                ;;
            --text-weight)
                if [[ -z "${2:-}" ]]; then
                    print_error "Option --text-weight requires a value"
                    exit 1
                fi
                TEXT_WEIGHT="--text-weight $2"
                shift 2
                ;;
            --image-weight)
                if [[ -z "${2:-}" ]]; then
                    print_error "Option --image-weight requires a value"
                    exit 1
                fi
                IMAGE_WEIGHT="--image-weight $2"
                shift 2
                ;;
            --min-confidence)
                if [[ -z "${2:-}" ]]; then
                    print_error "Option --min-confidence requires a value"
                    exit 1
                fi
                MIN_CONFIDENCE="--min-confidence $2"
                shift 2
                ;;
            --max-cost)
                if [[ -z "${2:-}" ]]; then
                    print_error "Option --max-cost requires a value"
                    exit 1
                fi
                MAX_COST="--max-cost $2"
                shift 2
                ;;
            --max-products)
                if [[ -z "${2:-}" ]]; then
                    print_error "Option --max-products requires a value"
                    exit 1
                fi
                MAX_PRODUCTS_FLAG="--max-products $2"
                MAX_PRODUCTS="$2"
                shift 2
                ;;
            --resume)
                RESUME_FLAG="--resume"
                shift
                ;;
            --clean-output)
                CLEAN_OUTPUT=true
                shift
                ;;
            # Legacy options for backward compatibility
            --model)
                if [[ -z "${2:-}" ]]; then
                    print_error "Option --model requires a value"
                    exit 1
                fi
                LLM_MODEL="--model $2"
                print_warning "Option --model is deprecated. Use --mode hybrid-llm instead."
                shift 2
                ;;
            --no-cache)
                CACHE_FLAG="--no-cache"
                print_warning "Option --no-cache is deprecated (old LLM matcher)"
                shift
                ;;
            --use-images)
                USE_IMAGES_FLAG="--use-images"
                print_warning "Option --use-images is deprecated. Use --multimodal instead."
                shift
                ;;
            --image-range)
                if [[ -z "${2:-}" ]] || [[ -z "${3:-}" ]]; then
                    print_error "Option --image-range requires two values (MIN MAX)"
                    exit 1
                fi
                IMAGE_UNCERTAINTY_FLAG="--image-uncertainty-range $2 $3"
                print_warning "Option --image-range is deprecated (old LLM matcher)"
                shift 3
                ;;
            -h|--help)
                show_help
                ;;
            *)
                print_error "Unknown option: $1"
                echo "Use --help for usage information"
                exit 1
                ;;
        esac
    done

    # Handle legacy 'llm' mode
    if [[ "$MATCHING_MODE" == "llm" ]]; then
        print_warning "Mode 'llm' is deprecated. Use 'hybrid-llm' for best results."
        print_info "Continuing with legacy LLM matcher..."
    fi
}

################################################################################
# Pre-flight Checks
################################################################################

preflight_checks() {
    print_header "Pre-flight Checks"

    # Check Python 3
    if ! command -v python3 &> /dev/null; then
        print_error "Python 3 is not installed or not in PATH"
        exit 1
    fi
    print_success "Python 3 found: $(python3 --version)"

    # Check required Python scripts exist based on mode
    if [[ "$MATCHING_MODE" == "fuzzy" ]]; then
        check_file_exists "$MATCHER_SCRIPT" "Fuzzy matcher script"
    elif [[ "$MATCHING_MODE" == "llm" ]]; then
        # Legacy LLM mode
        check_file_exists "$LLM_MATCHER_SCRIPT" "LLM product matcher script"
    elif [[ "$MATCHING_MODE" == "hybrid" ]] || [[ "$MATCHING_MODE" == "hybrid-llm" ]]; then
        check_file_exists "$HYBRID_MATCHER_SCRIPT" "Hybrid matcher script"
        check_file_exists "$SUPABASE_CLIENT_SCRIPT" "Supabase client script"
    fi
    check_file_exists "$COMPARE_SCRIPT" "Comparison script"
    check_file_exists "$REPORT_SCRIPT" "Report generation script"
    print_success "All required scripts found"

    # Check for Supabase environment variables if using hybrid modes
    if [[ "$MATCHING_MODE" == "hybrid" ]] || [[ "$MATCHING_MODE" == "hybrid-llm" ]]; then
        if [[ -z "${NEXT_PUBLIC_SUPABASE_URL:-}" ]]; then
            print_error "NEXT_PUBLIC_SUPABASE_URL environment variable not set"
            print_error "Hybrid mode requires Supabase database setup"
            print_info "Check your .env file or copy from template: cp .env.sample .env"
            print_info "See: apps/docs/SUPABASE_SETUP.md for setup instructions"
            exit 1
        fi
        if [[ -z "${NEXT_PUBLIC_SUPABASE_ANON_KEY:-}" ]]; then
            print_error "NEXT_PUBLIC_SUPABASE_ANON_KEY environment variable not set"
            print_error "Hybrid mode requires Supabase database setup"
            print_info "Check your .env file or copy from template: cp .env.sample .env"
            print_info "See: apps/docs/SUPABASE_SETUP.md for setup instructions"
            exit 1
        fi
        print_success "Supabase environment variables found"

        # Check database connection
        print_info "Verifying Supabase database connection..."
        if (cd apps/database && python3 -c "from supabase_client import SupabaseClient; SupabaseClient()" 2>&1 | grep -q "Supabase client initialized"); then
            print_success "Supabase database connection successful"
        else
            print_error "Failed to connect to Supabase database"
            print_info "Check your NEXT_PUBLIC_SUPABASE_URL and NEXT_PUBLIC_SUPABASE_ANON_KEY"
            print_info "Run manually to debug: cd apps/database && python3 supabase_client.py"
            exit 1
        fi
    fi

    # Check for OpenRouter API key if using hybrid-llm mode
    if [[ "$MATCHING_MODE" == "hybrid-llm" ]]; then
        if [[ -z "${OPENROUTER_API_KEY:-}" ]]; then
            print_error "OPENROUTER_API_KEY environment variable not set"
            print_error "Hybrid-LLM mode requires OpenRouter API key for LLM validation"
            print_info "Get API key from: https://openrouter.ai/keys"
            exit 1
        fi
        print_success "OpenRouter API key found"
    elif [[ "$MATCHING_MODE" == "llm" ]]; then
        # Legacy LLM mode
        if [[ -z "${OPENROUTER_API_KEY:-}" ]]; then
            print_warning "OPENROUTER_API_KEY environment variable not set"
            print_warning "LLM matching may fail without API key"
        else
            print_success "OpenRouter API key found"
        fi
    fi

    # Validate multimodal requirements
    if [[ -n "$MULTIMODAL_FLAG" ]]; then
        if [[ "$MATCHING_MODE" != "hybrid" ]] && [[ "$MATCHING_MODE" != "hybrid-llm" ]]; then
            print_error "--multimodal flag requires hybrid or hybrid-llm mode"
            exit 1
        fi
        print_info "Multi-modal matching enabled (text + image embeddings)"
    fi

    # Validate weight parameters
    if [[ -n "$TEXT_WEIGHT" ]] || [[ -n "$IMAGE_WEIGHT" ]]; then
        if [[ -z "$MULTIMODAL_FLAG" ]]; then
            print_error "--text-weight and --image-weight require --multimodal flag"
            exit 1
        fi
    fi

    # Validate resume flag
    if [[ -n "$RESUME_FLAG" ]]; then
        if [[ "$MATCHING_MODE" == "fuzzy" ]] || [[ "$MATCHING_MODE" == "llm" ]]; then
            print_error "--resume flag is only supported in hybrid and hybrid-llm modes"
            exit 1
        fi
        print_info "Resume mode: Will attempt to continue from previous checkpoint"
    fi

    # Check input data files exist (only if not using single product mode)
    if [[ -z "$PRODUCT_KEY" ]]; then
        check_file_exists "$THAIWATSADU_DATA" "Thai Watsadu product data"
    fi
    check_file_exists "$TEST_ANSWER_DATA" "Test answer data"
    print_success "All required data files found"

    # Check output directory exists and is writable
    if [[ ! -d "apps/output" ]]; then
        print_info "Creating output directory..."
        mkdir -p apps/output
    fi
    if [[ ! -w "apps/output" ]]; then
        print_error "Output directory is not writable: apps/output"
        exit 1
    fi
    print_success "Output directory is ready"

    # Clean output files if requested
    if [[ "$CLEAN_OUTPUT" == true ]]; then
        print_info "Cleaning old output files..."
        rm -f apps/output/product_matches.json
        rm -f apps/output/hybrid_matches.json
        rm -f apps/output/hybrid_llm_matches.json
        rm -f apps/output/gemini_matches_*.json
        rm -f apps/output/comparison_report.json
        rm -f apps/output/comparison_summary.txt
        print_success "Output files cleaned"
    fi

    # Create cache directory if using legacy LLM mode
    if [[ "$MATCHING_MODE" == "llm" ]] && [[ -z "$CACHE_FLAG" ]]; then
        if [[ ! -d "apps/.cache/llm_responses" ]]; then
            print_info "Creating LLM cache directory..."
            mkdir -p apps/.cache/llm_responses
        fi
    fi

    # Create image cache directory if using legacy image matching
    if [[ -n "$USE_IMAGES_FLAG" ]]; then
        if [[ ! -d "apps/.cache/image_embeddings" ]]; then
            print_info "Creating image embeddings cache directory..."
            mkdir -p apps/.cache/image_embeddings
        fi
        print_success "Legacy image matching enabled (CLIP - \$0 cost)"
    fi

    print_success "All pre-flight checks passed"
}

################################################################################
# Database Statistics Display
################################################################################

display_database_stats() {
    print_header "Database Statistics"

    print_info "Fetching database statistics from Supabase..."

    if python3 "$SUPABASE_CLIENT_SCRIPT" 2>&1 | tee /tmp/db_stats.txt; then
        # Parse and display key statistics
        if command -v jq &> /dev/null && [[ -f /tmp/db_stats.txt ]]; then
            print_success "Database statistics retrieved"
        else
            print_success "Database connection verified"
        fi
    else
        print_warning "Could not retrieve database statistics (non-critical)"
    fi

    rm -f /tmp/db_stats.txt
}

################################################################################
# Configuration Display
################################################################################

display_configuration() {
    print_header "Matching Configuration"

    echo -e "${COLOR_BOLD}Mode:${COLOR_RESET} $MATCHING_MODE"

    if [[ "$MATCHING_MODE" == "fuzzy" ]]; then
        echo "  Source: apps/matching_config.py"
        if [[ -n "$THRESHOLD_FLAG" ]]; then
            echo "  Threshold: ${THRESHOLD_FLAG#--threshold }"
        else
            echo "  Threshold: 70.0 (default)"
        fi
        echo "  Field Weights:"
        echo "    - Name: 40%"
        echo "    - Description: 30%"
        echo "    - Category: 20%"
        echo "    - Brand: 10%"
    elif [[ "$MATCHING_MODE" == "hybrid" ]] || [[ "$MATCHING_MODE" == "hybrid-llm" ]]; then
        echo "  Source: apps/database/database_config.py"
        echo "  Hybrid Scoring Weights:"
        echo "    - Vector similarity: 40%"
        echo "    - Fuzzy matching: 40%"
        if [[ "$MATCHING_MODE" == "hybrid-llm" ]]; then
            echo "    - LLM validation: 20%"
        fi
        if [[ -n "$MIN_CONFIDENCE" ]]; then
            echo "  Min Confidence: ${MIN_CONFIDENCE#--min-confidence }"
        else
            echo "  Min Confidence: 50.0 (default)"
        fi
        echo "  Vector Similarity Threshold: 0.7"
    fi

    if [[ -n "$MULTIMODAL_FLAG" ]]; then
        echo -e "\n${COLOR_BOLD}Multi-modal:${COLOR_RESET} Enabled"
        if [[ -n "$TEXT_WEIGHT" ]]; then
            echo "  Text Weight: ${TEXT_WEIGHT#--text-weight }"
        else
            echo "  Text Weight: 0.6 (default)"
        fi
        if [[ -n "$IMAGE_WEIGHT" ]]; then
            echo "  Image Weight: ${IMAGE_WEIGHT#--image-weight }"
        else
            echo "  Image Weight: 0.4 (default)"
        fi
    fi

    if [[ -n "$RETAILERS_FLAG" ]]; then
        echo -e "\n${COLOR_BOLD}Retailers:${COLOR_RESET} ${RETAILERS_FLAG#--retailers }"
    else
        echo -e "\n${COLOR_BOLD}Retailers:${COLOR_RESET} All (HomePro, DoHome, Boonthavorn, GlobalHouse, MegaHome)"
    fi

    if [[ -n "$PRODUCT_KEY" ]]; then
        echo -e "${COLOR_BOLD}Mode:${COLOR_RESET} Single product test"
        echo -e "${COLOR_BOLD}Product Key:${COLOR_RESET} $PRODUCT_KEY"
    elif [[ -n "$MAX_PRODUCTS_FLAG" ]]; then
        echo -e "${COLOR_BOLD}Limit:${COLOR_RESET} ${MAX_PRODUCTS_FLAG#--max-products } products"
    else
        echo -e "${COLOR_BOLD}Limit:${COLOR_RESET} All products (5,179)"
    fi

    if [[ "$MATCHING_MODE" == "hybrid-llm" ]] && [[ -n "$MAX_COST" ]]; then
        echo -e "${COLOR_BOLD}Max LLM Cost:${COLOR_RESET} ${MAX_COST#--max-cost } USD"
    fi

    echo ""
}

################################################################################
# Step 1: Product Matching
################################################################################

run_product_matching() {
    print_header "Step 1/4: Running Product Matching"

    local step_start=$(date +%s)
    local script_to_run=""
    local script_args=""

    # Configure matching based on mode
    if [[ "$MATCHING_MODE" == "fuzzy" ]]; then
        # Mode 1: Traditional fuzzy matching
        MATCHES_OUTPUT="apps/output/product_matches.json"
        script_to_run="$MATCHER_SCRIPT"
        script_args="$VERBOSE_FLAG $THRESHOLD_FLAG $RETAILERS_FLAG"

    elif [[ "$MATCHING_MODE" == "hybrid" ]] || [[ "$MATCHING_MODE" == "hybrid-llm" ]]; then
        # Mode 2 or 3: Hybrid matching (with or without LLM)
        if [[ "$MATCHING_MODE" == "hybrid" ]]; then
            MATCHES_OUTPUT="apps/output/hybrid_matches.json"
        else
            MATCHES_OUTPUT="apps/output/hybrid_llm_matches.json"
        fi

        # Handle single product test mode vs batch mode
        if [[ -n "$PRODUCT_KEY" ]]; then
            # Single product mode - use hybrid_matcher.py directly
            script_to_run="$HYBRID_MATCHER_SCRIPT"
            script_args="--product-key $PRODUCT_KEY $VERBOSE_FLAG $MIN_CONFIDENCE $MULTIMODAL_FLAG $TEXT_WEIGHT $IMAGE_WEIGHT"

            if [[ "$MATCHING_MODE" == "hybrid-llm" ]]; then
                script_args="$script_args --use-llm $MAX_COST"
            fi

            print_info "Mode: Single product test"
            print_info "Product key: $PRODUCT_KEY"
        else
            # Batch mode - use batch_hybrid_matcher.py for processing all products
            script_to_run="$BATCH_HYBRID_MATCHER_SCRIPT"
            script_args="--mode $MATCHING_MODE $VERBOSE_FLAG"

            # Add limit per product if specified
            if [[ -n "$LIMIT_PER_PRODUCT" ]]; then
                script_args="$script_args --limit-per-product $LIMIT_PER_PRODUCT"
            fi

            # Add min confidence if specified
            if [[ -n "$MIN_CONFIDENCE" ]]; then
                script_args="$script_args $MIN_CONFIDENCE"
            fi

            # Add max products for testing if specified
            if [[ -n "$MAX_PRODUCTS" ]]; then
                script_args="$script_args --max-products $MAX_PRODUCTS"
            fi

            # Add resume flag if specified
            if [[ -n "$RESUME_FLAG" ]]; then
                script_args="$script_args $RESUME_FLAG"
            fi

            # Enable LLM for hybrid-llm mode
            if [[ "$MATCHING_MODE" == "hybrid-llm" ]]; then
                script_args="$script_args --use-llm"
                if [[ -n "$MAX_COST" ]]; then
                    print_warning "Note: MAX_COST not implemented in batch hybrid matcher yet"
                fi
            fi

            print_info "Mode: Batch processing (all Thai Watsadu products)"
            if [[ -n "$MAX_PRODUCTS" ]]; then
                print_info "Limited to first $MAX_PRODUCTS products for testing"
            fi
        fi

    elif [[ "$MATCHING_MODE" == "llm" ]]; then
        # Legacy LLM mode
        MATCHES_OUTPUT="apps/output/gemini_matches_${MATCHING_MODE}.json"
        script_to_run="$LLM_MATCHER_SCRIPT"
        script_args="--mode $MATCHING_MODE $VERBOSE_FLAG $THRESHOLD_FLAG $RETAILERS_FLAG $LLM_MODEL $MAX_COST $CACHE_FLAG $USE_IMAGES_FLAG $IMAGE_UNCERTAINTY_FLAG $MAX_PRODUCTS_FLAG"
    fi

    print_info "Matching mode: ${MATCHING_MODE}"
    print_info "Executing product matcher..."
    print_info "Command: python3 ${script_to_run} ${script_args}"

    # Execute product matcher
    if python3 "$script_to_run" $script_args; then
        # Verify output file was created
        if [[ ! -f "$MATCHES_OUTPUT" ]]; then
            print_error "Product matches file was not created: ${MATCHES_OUTPUT}"
            exit 1
        fi

        local file_size=$(get_file_size "$MATCHES_OUTPUT")
        local formatted_size=$(format_size "$file_size")

        # Count matches
        local match_count=0
        if command -v jq &> /dev/null; then
            if [[ -n "$PRODUCT_KEY" ]]; then
                # Single product mode - count matches array
                match_count=$(jq '.matches | length' "$MATCHES_OUTPUT" 2>/dev/null || echo "0")
            else
                # Batch mode - count products
                match_count=$(jq 'length' "$MATCHES_OUTPUT" 2>/dev/null || echo "0")
            fi
        fi

        local step_end=$(date +%s)
        local step_duration=$((step_end - step_start))

        print_success "Product matching completed in ${step_duration}s"
        print_info "Output file: ${MATCHES_OUTPUT} (${formatted_size})"

        if [[ -n "$PRODUCT_KEY" ]]; then
            if [[ "$match_count" -gt 0 ]]; then
                print_info "Matches found: ${match_count}"

                # Display top matches summary
                if command -v jq &> /dev/null && [[ -n "$VERBOSE_FLAG" ]]; then
                    echo -e "\n${COLOR_BOLD}Top 5 Matches:${COLOR_RESET}"
                    jq -r '.matches[:5] | .[] | "  [\(.hybrid_score // .similarity_score)] \(.retailer): \(.name)"' "$MATCHES_OUTPUT" 2>/dev/null || true
                fi
            else
                print_warning "No matches found for product key: $PRODUCT_KEY"
            fi
        else
            if [[ "$match_count" -gt 0 ]]; then
                print_info "Products matched: ${match_count}"
            fi
        fi

        # Display hybrid statistics if applicable
        if [[ "$MATCHING_MODE" == "hybrid" ]] || [[ "$MATCHING_MODE" == "hybrid-llm" ]]; then
            if command -v jq &> /dev/null && [[ -n "$VERBOSE_FLAG" ]]; then
                echo -e "\n${COLOR_BOLD}Match Statistics:${COLOR_RESET}"

                # Average scores
                local avg_vector=$(jq '[.matches[].vector_similarity] | add / length' "$MATCHES_OUTPUT" 2>/dev/null || echo "N/A")
                local avg_fuzzy=$(jq '[.matches[].fuzzy_score] | add / length' "$MATCHES_OUTPUT" 2>/dev/null || echo "N/A")
                local avg_hybrid=$(jq '[.matches[].hybrid_score] | add / length' "$MATCHES_OUTPUT" 2>/dev/null || echo "N/A")

                if [[ "$avg_vector" != "N/A" ]]; then
                    printf "  Avg vector similarity: %.3f\n" "$avg_vector" 2>/dev/null || echo "  Avg vector similarity: $avg_vector"
                fi
                if [[ "$avg_fuzzy" != "N/A" ]]; then
                    printf "  Avg fuzzy score: %.1f\n" "$avg_fuzzy" 2>/dev/null || echo "  Avg fuzzy score: $avg_fuzzy"
                fi
                if [[ "$avg_hybrid" != "N/A" ]]; then
                    printf "  Avg hybrid score: %.1f\n" "$avg_hybrid" 2>/dev/null || echo "  Avg hybrid score: $avg_hybrid"
                fi

                # Confidence distribution
                local high_conf=$(jq '[.matches[].confidence] | map(select(. == "high")) | length' "$MATCHES_OUTPUT" 2>/dev/null || echo "0")
                local med_conf=$(jq '[.matches[].confidence] | map(select(. == "medium")) | length' "$MATCHES_OUTPUT" 2>/dev/null || echo "0")
                local low_conf=$(jq '[.matches[].confidence] | map(select(. == "low")) | length' "$MATCHES_OUTPUT" 2>/dev/null || echo "0")

                if [[ "$high_conf" -gt 0 ]] || [[ "$med_conf" -gt 0 ]] || [[ "$low_conf" -gt 0 ]]; then
                    echo "  Confidence: High=$high_conf, Medium=$med_conf, Low=$low_conf"
                fi
            fi
        fi

        # Display LLM statistics if applicable
        if [[ "$MATCHING_MODE" == "hybrid-llm" ]] || [[ "$MATCHING_MODE" == "llm" ]]; then
            if [[ "$MATCHING_MODE" == "llm" ]]; then
                local report_file="apps/output/gemini_report_${MATCHING_MODE}.json"
                if [[ -f "$report_file" ]] && command -v jq &> /dev/null; then
                    echo -e "\n${COLOR_BOLD}LLM Statistics:${COLOR_RESET}"
                    local total_cost=$(jq -r '.statistics.api_usage.total_cost // 0' "$report_file" 2>/dev/null || echo "0")
                    local llm_calls=$(jq -r '.statistics.matching_stats.llm_api_calls // 0' "$report_file" 2>/dev/null || echo "0")
                    echo "  Total API calls: ${llm_calls}"
                    echo "  Total cost: \$${total_cost}"
                fi
            else
                # Hybrid-LLM mode statistics
                if command -v jq &> /dev/null; then
                    local llm_validated=$(jq '[.matches[].llm_score] | map(select(. != null)) | length' "$MATCHES_OUTPUT" 2>/dev/null || echo "0")
                    if [[ "$llm_validated" -gt 0 ]]; then
                        echo -e "\n${COLOR_BOLD}LLM Validation:${COLOR_RESET}"
                        echo "  Products validated: ${llm_validated}"
                        local avg_llm=$(jq '[.matches[].llm_score] | map(select(. != null)) | add / length' "$MATCHES_OUTPUT" 2>/dev/null || echo "N/A")
                        if [[ "$avg_llm" != "N/A" ]]; then
                            printf "  Avg LLM score: %.1f\n" "$avg_llm" 2>/dev/null || echo "  Avg LLM score: $avg_llm"
                        fi
                    fi
                fi
            fi
        fi
    else
        print_error "Product matching failed"
        exit 1
    fi
}

################################################################################
# Step 2: Match Validation
################################################################################

run_match_validation() {
    print_header "Step 2/4: Validating Matches Against Ground Truth"

    local step_start=$(date +%s)

    print_info "Executing match validation..."
    print_info "Command: python3 ${COMPARE_SCRIPT} ${VERBOSE_FLAG} ${THRESHOLD_FLAG} ${RETAILERS_FLAG}"

    # Execute comparison script
    if python3 "$COMPARE_SCRIPT" $VERBOSE_FLAG $THRESHOLD_FLAG $RETAILERS_FLAG; then
        # Verify output files were created
        local files_created=0

        if [[ -f "$COMPARISON_OUTPUT" ]]; then
            local file_size=$(get_file_size "$COMPARISON_OUTPUT")
            local formatted_size=$(format_size "$file_size")
            print_success "Comparison report created: ${COMPARISON_OUTPUT} (${formatted_size})"
            files_created=$((files_created + 1))
        fi

        if [[ -f "$COMPARISON_SUMMARY" ]]; then
            local file_size=$(get_file_size "$COMPARISON_SUMMARY")
            local formatted_size=$(format_size "$file_size")
            print_success "Comparison summary created: ${COMPARISON_SUMMARY} (${formatted_size})"
            files_created=$((files_created + 1))

            # Display key metrics from summary
            if [[ -f "$COMPARISON_SUMMARY" ]]; then
                print_info "Key Metrics:"
                grep -E "(Precision|Recall|F1|Accuracy)" "$COMPARISON_SUMMARY" 2>/dev/null | while read -r line; do
                    echo "  $line"
                done || true
            fi
        fi

        if [[ "$files_created" -eq 0 ]]; then
            print_warning "No output files were created by validation script"
        fi

        local step_end=$(date +%s)
        local step_duration=$((step_end - step_start))

        print_success "Match validation completed in ${step_duration}s"
    else
        print_error "Match validation failed"
        exit 1
    fi
}

################################################################################
# Step 2.5: Per-Retailer F1 Analysis
################################################################################

run_retailer_analysis() {
    print_header "Step 2.5/4: Measuring Per-Retailer F1 Scores"

    local step_start=$(date +%s)

    print_info "Executing retailer pattern analysis..."
    print_info "Command: python3 apps/research/retailer_pattern_analysis.py --verbose"

    # Execute retailer analysis script
    if python3 apps/research/retailer_pattern_analysis.py --verbose; then
        local step_end=$(date +%s)
        local step_duration=$((step_end - step_start))

        print_success "Per-retailer F1 analysis completed in ${step_duration}s"
        print_info "Review output above for retailer-specific performance metrics"
    else
        print_warning "Per-retailer F1 analysis failed (non-critical)"
        print_info "Continuing with workflow..."
    fi
}

################################################################################
# Step 3: HTML Report Generation
################################################################################

run_html_report_generation() {
    print_header "Step 4/4: Generating HTML Report"

    local step_start=$(date +%s)

    # Determine which matches file to use based on mode
    local input_flag=""
    if [[ -f "$MATCHES_OUTPUT" ]]; then
        input_flag="--input $MATCHES_OUTPUT"
    fi

    print_info "Executing HTML report generator..."
    print_info "Command: python3 ${REPORT_SCRIPT} ${input_flag} ${VERBOSE_FLAG}"

    # Execute report generation script
    if python3 "$REPORT_SCRIPT" $input_flag $VERBOSE_FLAG; then
        # Verify HTML report was created
        if [[ ! -f "$HTML_REPORT" ]]; then
            print_error "HTML report was not created: ${HTML_REPORT}"
            exit 1
        fi

        local file_size=$(get_file_size "$HTML_REPORT")
        local formatted_size=$(format_size "$file_size")

        local step_end=$(date +%s)
        local step_duration=$((step_end - step_start))

        print_success "HTML report generation completed in ${step_duration}s"
        print_info "Report file: ${HTML_REPORT} (${formatted_size})"
    else
        print_error "HTML report generation failed"
        exit 1
    fi
}

################################################################################
# Workflow Summary
################################################################################

display_summary() {
    print_header "Workflow Complete!"

    local end_time=$(date +%s)
    local total_duration=$((end_time - START_TIME))

    print_success "All steps completed successfully"
    print_info "Total execution time: ${total_duration}s"

    echo -e "\n${COLOR_BOLD}Matching Mode:${COLOR_RESET} $MATCHING_MODE"

    if [[ -n "$PRODUCT_KEY" ]]; then
        echo -e "${COLOR_BOLD}Test Mode:${COLOR_RESET} Single product (${PRODUCT_KEY})"
    fi

    echo -e "\n${COLOR_BOLD}Generated Files:${COLOR_RESET}"

    if [[ -f "$MATCHES_OUTPUT" ]]; then
        local size=$(format_size "$(get_file_size "$MATCHES_OUTPUT")")
        echo -e "  ${COLOR_GREEN}✓${COLOR_RESET} ${MATCHES_OUTPUT} (${size})"

        # Display key metrics from matches file
        if command -v jq &> /dev/null; then
            if [[ -n "$PRODUCT_KEY" ]]; then
                local match_count=$(jq '.matches | length' "$MATCHES_OUTPUT" 2>/dev/null || echo "0")
                echo "     └─ $match_count matches found"
            else
                local product_count=$(jq 'length' "$MATCHES_OUTPUT" 2>/dev/null || echo "0")
                echo "     └─ $product_count products processed"
            fi
        fi
    fi

    if [[ -f "$COMPARISON_OUTPUT" ]]; then
        local size=$(format_size "$(get_file_size "$COMPARISON_OUTPUT")")
        echo -e "  ${COLOR_GREEN}✓${COLOR_RESET} ${COMPARISON_OUTPUT} (${size})"
    fi

    if [[ -f "$COMPARISON_SUMMARY" ]]; then
        local size=$(format_size "$(get_file_size "$COMPARISON_SUMMARY")")
        echo -e "  ${COLOR_GREEN}✓${COLOR_RESET} ${COMPARISON_SUMMARY} (${size})"

        # Extract and display key metrics
        if [[ -f "$COMPARISON_SUMMARY" ]]; then
            echo -e "\n${COLOR_BOLD}Performance Metrics:${COLOR_RESET}"
            grep -E "(Precision|Recall|F1|Accuracy)" "$COMPARISON_SUMMARY" 2>/dev/null | while read -r line; do
                echo "  $line"
            done || true
        fi
    fi

    if [[ -f "$HTML_REPORT" ]]; then
        local size=$(format_size "$(get_file_size "$HTML_REPORT")")
        echo -e "\n  ${COLOR_GREEN}✓${COLOR_RESET} ${HTML_REPORT} (${size})"
    fi

    # Display mode-specific summary
    if [[ "$MATCHING_MODE" == "hybrid" ]] || [[ "$MATCHING_MODE" == "hybrid-llm" ]]; then
        echo -e "\n${COLOR_BOLD}Hybrid Matching Summary:${COLOR_RESET}"
        echo "  Mode: $MATCHING_MODE"
        if [[ -n "$MULTIMODAL_FLAG" ]]; then
            echo "  Multi-modal: Enabled (text + image embeddings)"
        fi
        if [[ "$MATCHING_MODE" == "hybrid-llm" ]]; then
            echo "  LLM validation: Enabled"
        fi
    fi

    echo -e "\n${COLOR_BOLD}Next Steps:${COLOR_RESET}"

    if [[ -z "$PRODUCT_KEY" ]]; then
        echo "  • Open the HTML report in your browser:"
        echo "    open ${HTML_REPORT}"
        echo "  • Review the comparison summary:"
        echo "    cat ${COMPARISON_SUMMARY}"
    else
        echo "  • Review the match results:"
        echo "    cat ${MATCHES_OUTPUT} | jq '.'"
        echo "  • Run batch processing on all products:"
        echo "    ./scripts/run_workflow.sh --mode $MATCHING_MODE"
    fi

    if [[ "$MATCHING_MODE" == "fuzzy" ]]; then
        echo "  • Try hybrid mode for better accuracy:"
        echo "    ./scripts/run_workflow.sh --mode hybrid --verbose"
    fi

    echo ""
}

################################################################################
# Signal Handling
################################################################################

trap 'print_error "Workflow interrupted by user (Ctrl+C)"; exit 1' INT TERM

################################################################################
# Main Execution
################################################################################

main() {
    # Parse command-line arguments
    parse_arguments "$@"

    # Load environment variables from .env file
    load_env_file

    # Display welcome message
    echo -e "${COLOR_BOLD}Product Matching Workflow${COLOR_RESET}"
    echo -e "Started at: $(date '+%Y-%m-%d %H:%M:%S')\n"

    # Run preflight checks
    preflight_checks

    # Display configuration
    display_configuration

    # Display database stats if using hybrid mode
    if [[ "$MATCHING_MODE" == "hybrid" ]] || [[ "$MATCHING_MODE" == "hybrid-llm" ]]; then
        display_database_stats
    fi

    # Execute workflow steps
    run_product_matching

    # Skip validation and reporting steps in single-product test mode
    if [[ -n "$PRODUCT_KEY" ]]; then
        print_info "Skipping validation and reporting in single-product test mode"
        echo -e "\n${COLOR_BOLD}Single Product Test Complete${COLOR_RESET}"
        echo "  Product Key: $PRODUCT_KEY"
        echo "  Output File: $MATCHES_OUTPUT"
        echo ""

        if [[ -f "$MATCHES_OUTPUT" ]]; then
            echo -e "${COLOR_BOLD}Match Results:${COLOR_RESET}"
            if command -v jq &> /dev/null; then
                jq '.' "$MATCHES_OUTPUT"
            else
                cat "$MATCHES_OUTPUT"
            fi
        fi

        exit 0
    fi

    # Run remaining workflow steps for batch mode
    run_match_validation
    run_retailer_analysis
    run_html_report_generation

    # Display summary
    display_summary

    # Exit successfully
    exit 0
}

# Execute main function with all arguments
main "$@"
