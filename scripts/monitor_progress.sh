#!/bin/bash
################################################################################
# Monitor Batch Hybrid Matching Progress
################################################################################
# Description: Real-time monitoring of batch hybrid matching progress
# Usage: ./scripts/monitor_progress.sh
################################################################################

echo "========================================="
echo "Batch Matching Progress Monitor"
echo "========================================="
echo ""

# Check if process is running
if pgrep -f "batch_hybrid_matcher.py" > /dev/null; then
    echo "✓ Process is RUNNING"
else
    echo "✗ Process is NOT running"
fi

echo ""

# Check checkpoint progress
CHECKPOINT=$(ls -t apps/output/.matching_state/.matching_state_hybrid_*.json 2>/dev/null | head -1)

if [ -f "$CHECKPOINT" ]; then
    echo "Latest Checkpoint:"
    echo "  File: $(basename $CHECKPOINT)"
    echo "  Time: $(stat -f "%Sm" -t "%Y-%m-%d %H:%M:%S" "$CHECKPOINT")"
    echo ""

    # Extract progress
    PROGRESS=$(cat "$CHECKPOINT" | jq '.progress')
    echo "Progress:"
    echo "$PROGRESS" | jq -r '"  Completed: \(.products_processed)/\(.total_products)"'

    # Calculate percentage
    COMPLETED=$(echo "$PROGRESS" | jq '.products_processed')
    TOTAL=$(echo "$PROGRESS" | jq '.total_products')
    REMAINING=$((TOTAL - COMPLETED))
    PERCENT=$(echo "scale=2; $COMPLETED * 100 / $TOTAL" | bc)

    echo "  Remaining: $REMAINING"
    echo "  Percentage: ${PERCENT}%"
    echo ""

    # Estimate time remaining (assuming 10 seconds per product with 2 workers)
    # With 2 workers, effective rate is ~5 seconds per product
    SECONDS_REMAINING=$((REMAINING * 5))
    HOURS=$((SECONDS_REMAINING / 3600))
    MINUTES=$(((SECONDS_REMAINING % 3600) / 60))

    echo "Estimated Time Remaining:"
    echo "  ~${HOURS}h ${MINUTES}m (at 5 sec/product with 2 workers)"
else
    echo "No checkpoint file found"
fi

echo ""

# Show recent log activity
echo "Recent Activity (last 10 lines):"
echo "========================================="
tail -10 batch_matching.log 2>/dev/null || echo "No log file found"

echo ""
echo "========================================="
echo "Monitor commands:"
echo "  Watch progress: watch -n 30 ./scripts/monitor_progress.sh"
echo "  View live logs: tail -f batch_matching.log"
echo "  Check process:  ps aux | grep batch_hybrid_matcher"
echo "========================================="
