#!/bin/bash
#
# Overnight Comprehensive E2E Matcher Test Suite
# Expected runtime: 4-6 hours
# Total iterations: 20+
#

# Create results directory with timestamp
TIMESTAMP=$(date +%Y%m%d_%H%M%S)
RESULTS_DIR="test_results/overnight_${TIMESTAMP}"
mkdir -p "$RESULTS_DIR"

echo "================================================================"
echo "  OVERNIGHT E2E MATCHER TEST SUITE"
echo "  Started: $(date)"
echo "  Results: $RESULTS_DIR"
echo "================================================================"

# Function to run test and save results
run_test() {
    local test_name=$1
    local command=$2
    local iteration=$3

    echo ""
    echo "[$iteration] Running: $test_name"
    echo "Command: $command"
    echo "Start time: $(date +%H:%M:%S)"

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

# Initialize summary CSV
echo "Iteration,Test,Recall,Precision,F1_Score" > "$RESULTS_DIR/summary.csv"

# Base command
BASE_CMD="uv run adws/adw_e2e_auto_matcher.py --validation-model haiku"

# ===== PHASE 1: SCALE TESTING (Different product counts) =====
echo -e "\n\n===== PHASE 1: SCALE TESTING ====="

run_test "50_products" "$BASE_CMD --max-products 50 --retailers HomePro" 1
run_test "100_products" "$BASE_CMD --max-products 100 --retailers HomePro" 2
run_test "200_products" "$BASE_CMD --max-products 200 --retailers HomePro" 3
run_test "300_products" "$BASE_CMD --max-products 300 --retailers HomePro" 4
run_test "500_products" "$BASE_CMD --max-products 500 --retailers HomePro" 5
run_test "1000_products" "$BASE_CMD --max-products 1000 --retailers HomePro" 6

# ===== PHASE 2: SAMPLING STRATEGIES (100 products each) =====
echo -e "\n\n===== PHASE 2: SAMPLING STRATEGIES ====="

run_test "100_first_sampling" "$BASE_CMD --max-products 100 --product-sampling first --retailers HomePro" 7
run_test "100_random_sampling_1" "$BASE_CMD --max-products 100 --product-sampling random --retailers HomePro" 8
run_test "100_random_sampling_2" "$BASE_CMD --max-products 100 --product-sampling random --retailers HomePro" 9
run_test "100_random_sampling_3" "$BASE_CMD --max-products 100 --product-sampling random --retailers HomePro" 10
run_test "100_stratified_sampling" "$BASE_CMD --max-products 100 --product-sampling stratified --retailers HomePro" 11

# ===== PHASE 3: MULTI-RETAILER TESTING =====
echo -e "\n\n===== PHASE 3: MULTI-RETAILER TESTING ====="

run_test "100_homepro_only" "$BASE_CMD --max-products 100 --retailers HomePro" 12
run_test "100_dohome_only" "$BASE_CMD --max-products 100 --retailers DoHome" 13
run_test "100_boonthavorn_only" "$BASE_CMD --max-products 100 --retailers Boonthavorn" 14
run_test "100_globalhouse_only" "$BASE_CMD --max-products 100 --retailers GlobalHouse" 15
run_test "100_megahome_only" "$BASE_CMD --max-products 100 --retailers MegaHome" 16
run_test "100_all_retailers" "$BASE_CMD --max-products 100 --retailers HomePro DoHome Boonthavorn GlobalHouse MegaHome" 17

# ===== PHASE 4: THRESHOLD TESTING =====
echo -e "\n\n===== PHASE 4: THRESHOLD TESTING ====="

run_test "100_threshold_20" "$BASE_CMD --max-products 100 --retailers HomePro --fuzzy-threshold 20" 18
run_test "100_threshold_25_default" "$BASE_CMD --max-products 100 --retailers HomePro --fuzzy-threshold 25" 19
run_test "100_threshold_30" "$BASE_CMD --max-products 100 --retailers HomePro --fuzzy-threshold 30" 20
run_test "100_threshold_35" "$BASE_CMD --max-products 100 --retailers HomePro --fuzzy-threshold 35" 21

# ===== PHASE 5: MULTI-MODAL TESTING =====
echo -e "\n\n===== PHASE 5: MULTI-MODAL TESTING ====="

run_test "100_text_only" "$BASE_CMD --max-products 100 --retailers HomePro --no-attributes" 22
run_test "100_with_attributes" "$BASE_CMD --max-products 100 --retailers HomePro --use-attributes" 23
run_test "100_with_images" "$BASE_CMD --max-products 100 --retailers HomePro --use-images --image-weight 0.2" 24
run_test "100_full_multimodal" "$BASE_CMD --max-products 100 --retailers HomePro --use-images --use-attributes" 25
run_test "100_smart_images" "$BASE_CMD --max-products 100 --retailers HomePro --use-images --smart-image-matching" 26

# ===== PHASE 6: CONSISTENCY CHECK (Same config, multiple runs) =====
echo -e "\n\n===== PHASE 6: CONSISTENCY CHECK ====="

for i in {1..5}; do
    run_test "consistency_run_$i" "$BASE_CMD --max-products 100 --retailers HomePro" $((26 + i))
done

# ===== Generate Final Report =====
echo -e "\n\n================================================================"
echo "  TEST SUITE COMPLETED"
echo "  Ended: $(date)"
echo "================================================================"

# Calculate average metrics
echo -e "\n===== SUMMARY STATISTICS ====="
python3 << EOF
import csv
import statistics

with open('$RESULTS_DIR/summary.csv', 'r') as f:
    reader = csv.DictReader(f)
    data = list(reader)

# Overall statistics
recalls = [float(row['Recall']) for row in data if row['Recall']]
precisions = [float(row['Precision']) for row in data if row['Precision']]
f1_scores = [float(row['F1_Score']) for row in data if row['F1_Score']]

print(f"OVERALL METRICS ({len(recalls)} successful tests):")
print(f"  Recall:    Mean={statistics.mean(recalls):.1f}%, Std={statistics.stdev(recalls) if len(recalls)>1 else 0:.1f}%")
print(f"  Precision: Mean={statistics.mean(precisions):.1f}%, Std={statistics.stdev(precisions) if len(precisions)>1 else 0:.1f}%")
print(f"  F1-Score:  Mean={statistics.mean(f1_scores):.1f}%, Std={statistics.stdev(f1_scores) if len(f1_scores)>1 else 0:.1f}%")

# Best and worst performers
best_recall = max(data, key=lambda x: float(x['Recall']) if x['Recall'] else 0)
worst_recall = min(data, key=lambda x: float(x['Recall']) if x['Recall'] else 100)
print(f"\nBEST RECALL:  {best_recall['Test']} = {best_recall['Recall']}%")
print(f"WORST RECALL: {worst_recall['Test']} = {worst_recall['Recall']}%")

# Phase-specific analysis
print("\nPHASE ANALYSIS:")

# Scale testing (iterations 1-6)
scale_tests = [float(row['Recall']) for row in data[:6] if row['Recall']]
if scale_tests:
    print(f"  Scale Testing:     Mean Recall={statistics.mean(scale_tests):.1f}%")

# Multi-retailer (iterations 12-17)
retailer_tests = [float(row['Recall']) for row in data[11:17] if row['Recall']]
if retailer_tests:
    print(f"  Multi-Retailer:    Mean Recall={statistics.mean(retailer_tests):.1f}%")

# Consistency check (last 5 iterations)
consistency_tests = [float(row['Recall']) for row in data[-5:] if row['Recall']]
if consistency_tests:
    print(f"  Consistency Check: Mean={statistics.mean(consistency_tests):.1f}%, Std={statistics.stdev(consistency_tests) if len(consistency_tests)>1 else 0:.1f}%")

# Save detailed report
with open('$RESULTS_DIR/final_report.txt', 'w') as f:
    f.write(f"Test completed at: $(date)\n")
    f.write(f"Total iterations: {len(data)}\n")
    f.write(f"Mean Recall: {statistics.mean(recalls):.1f}%\n")
    f.write(f"Mean Precision: {statistics.mean(precisions):.1f}%\n")
    f.write(f"Mean F1-Score: {statistics.mean(f1_scores):.1f}%\n")
EOF

echo -e "\nResults saved to: $RESULTS_DIR"
echo "  - Individual test outputs: ${RESULTS_DIR}/*.txt"
echo "  - Summary CSV: ${RESULTS_DIR}/summary.csv"
echo "  - Final report: ${RESULTS_DIR}/final_report.txt"

# Check if 90% recall target was achieved
echo -e "\n===== TARGET CHECK ====="
python3 << EOF
import csv
with open('$RESULTS_DIR/summary.csv', 'r') as f:
    reader = csv.DictReader(f)
    data = list(reader)

recalls = [float(row['Recall']) for row in data if row['Recall']]
achieved_90 = sum(1 for r in recalls if r >= 90.0)
total = len(recalls)

if achieved_90 > 0:
    print(f"✅ TARGET ACHIEVED: {achieved_90}/{total} tests reached 90%+ recall!")
else:
    best = max(recalls)
    print(f"⚠️  Target not achieved. Best recall: {best:.1f}% (Target: 90%)")
    print(f"   Gap to target: {90.0 - best:.1f} percentage points")
EOF

echo -e "\n================================================================"
echo "  ALL TESTS COMPLETE!"
echo "================================================================"