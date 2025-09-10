#!/bin/bash

echo "Cleaning project..."

# Remove result directories
rm -rf discovery_results/ comprehensive_results/ test_output/

# Remove Python cache
rm -rf __pycache__/
find . -name "*.pyc" -delete

# Remove temporary files
rm -f *.log *.tmp *.temp

echo "✅ Project cleaned!"
