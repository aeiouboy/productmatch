#!/bin/bash
#
# RESUMABLE Overnight Comprehensive E2E Matcher Test Suite
# Can continue from where it left off if interrupted
#

# Check if we're resuming or starting fresh
if [ "$1" == "--resume" ] && [ -n "$2" ]; then
    RESULTS_DIR="$2"
    echo "Resuming tests in: $RESULTS_DIR"

    # Check what iteration we're at
    if [ -f "$RESULTS_DIR/progress.txt" ]; then
        LAST_ITERATION=$(cat "$RESULTS_DIR/progress.txt")
        echo "Resuming from iteration: $LAST_ITERATION"
    else
        echo "Error: No progress file found in $RESULTS_DIR"
        exit 1
    fi
else
    # Create new results directory
    TIMESTAMP=$(date +%Y%m%d_%H%M%S)
    RESULTS_DIR="test_results/overnight_${TIMESTAMP}"
    mkdir -p "$RESULTS_DIR"
    LAST_ITERATION=0

    # Initialize summary CSV
    echo "Iteration,Test,Recall,Precision,F1_Score" > "$RESULTS_DIR/summary.csv"

    echo "Starting fresh test suite"
    echo "Results: $RESULTS_DIR"
fi

echo "================================================================"
echo "  RESUMABLE E2E MATCHER TEST SUITE"
echo "  Time: $(date)"
echo "  Results: $RESULTS_DIR"
echo "================================================================"

# Function to run test and save results
run_test() {
    local test_name=$1
    local command=$2
    local iteration=$3

    # Skip if already completed
    if [ $iteration -le $LAST_ITERATION ]; then
        echo "[$iteration] Skipping completed test: $test_name"
        return
    fi

    echo ""
    echo "[$iteration] Running: $test_name"
    echo "Command: $command"
    echo "Start time: $(date +%H:%M:%S)"

    # Save current progress
    echo "$iteration" > "$RESULTS_DIR/progress.txt"

    # Run command and save output
    output_file="$RESULTS_DIR/${iteration}_${test_name// /_}.txt"
    eval "$command" > "$output_file" 2>&1

    # Extract key metrics
    recall=$(grep "Recall:" "$output_file" | head -1 | grep -oE '[0-9]+\.[0-9]+' | head -1)
    precision=$(grep "Precision:" "$output_file" | head -1 | grep -oE '[0-9]+\.[0-9]+' | head -1)
    f1_score=$(grep "F1-Score:" "$output_file" | head -1 | grep -oE '[0-9]+\.[0-9]+' | head -1)

    echo "Results: Recall=$recall%, Precision=$precision%, F1=$f1_score%"
    echo "$iteration,$test_name,$recall,$precision,$f1_score" >> "$RESULTS_DIR/summary.csv"
}

# Base command
BASE_CMD="uv run adws/adw_e2e_auto_matcher.py --validation-model haiku"

# Define all tests
echo -e "\n===== TEST SUITE ====="

# Phase 1: Scale Testing
run_test "50_products" "$BASE_CMD --max-products 50 --retailers HomePro" 1
run_test "100_products" "$BASE_CMD --max-products 100 --retailers HomePro" 2
run_test "200_products" "$BASE_CMD --max-products 200 --retailers HomePro" 3
run_test "300_products" "$BASE_CMD --max-products 300 --retailers HomePro" 4
run_test "500_products" "$BASE_CMD --max-products 500 --retailers HomePro" 5

# Phase 2: Sampling Strategies
run_test "100_random_sampling_1" "$BASE_CMD --max-products 100 --product-sampling random --retailers HomePro" 6
run_test "100_random_sampling_2" "$BASE_CMD --max-products 100 --product-sampling random --retailers HomePro" 7
run_test "100_stratified_sampling" "$BASE_CMD --max-products 100 --product-sampling stratified --retailers HomePro" 8

# Phase 3: Multi-Retailer
run_test "100_dohome" "$BASE_CMD --max-products 100 --retailers DoHome" 9
run_test "100_all_retailers" "$BASE_CMD --max-products 100 --retailers HomePro DoHome Boonthavorn" 10

# Phase 4: Threshold Testing
run_test "100_threshold_20" "$BASE_CMD --max-products 100 --retailers HomePro --fuzzy-threshold 20" 11
run_test "100_threshold_30" "$BASE_CMD --max-products 100 --retailers HomePro --fuzzy-threshold 30" 12
run_test "100_threshold_35" "$BASE_CMD --max-products 100 --retailers HomePro --fuzzy-threshold 35" 13

# Phase 5: Multi-Modal
run_test "100_with_images" "$BASE_CMD --max-products 100 --retailers HomePro --use-images --image-weight 0.2" 14
run_test "100_smart_images" "$BASE_CMD --max-products 100 --retailers HomePro --use-images --smart-image-matching" 15

# Mark as complete
echo "COMPLETE" > "$RESULTS_DIR/progress.txt"

echo -e "\n================================================================"
echo "  TEST SUITE COMPLETED"
echo "  Ended: $(date)"
echo "================================================================"

# Generate summary
echo -e "\n===== SUMMARY ====="
python3 << EOF
import csv
import statistics

with open('$RESULTS_DIR/summary.csv', 'r') as f:
    reader = csv.DictReader(f)
    data = list(reader)

if data:
    recalls = [float(row['Recall']) for row in data if row['Recall']]
    if recalls:
        print(f"Tests completed: {len(recalls)}")
        print(f"Mean Recall: {statistics.mean(recalls):.1f}%")
        print(f"Best Recall: {max(recalls):.1f}%")
        print(f"Worst Recall: {min(recalls):.1f}%")

        # Check target
        achieved_90 = sum(1 for r in recalls if r >= 90.0)
        if achieved_90 > 0:
            print(f"✅ TARGET ACHIEVED: {achieved_90}/{len(recalls)} tests reached 90%+ recall!")
        else:
            print(f"⚠️  Best recall: {max(recalls):.1f}% (Target: 90%)")
EOF

echo -e "\nResults saved to: $RESULTS_DIR"
echo ""
echo "TO RESUME IF INTERRUPTED:"
echo "  ./scripts/overnight_e2e_test_resumable.sh --resume $RESULTS_DIR"
echo ""