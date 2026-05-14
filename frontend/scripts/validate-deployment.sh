#!/bin/bash
#
# Deployment Validation Script
# 
# Validates that the deployed CSS files contain all required styles.
# Run this after deployment to ensure the production site has proper styling.
#
# Usage: ./scripts/validate-deployment.sh [deploy-path]
#
# Default deploy path: /var/www/chatapp

set -e

DEPLOY_PATH="${1:-/var/www/chatapp}"
ASSETS_PATH="$DEPLOY_PATH/assets"

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

echo ""
echo "🔍 Deployment Validation"
echo "========================"
echo ""
echo "Deploy path: $DEPLOY_PATH"
echo ""

# Check if deploy path exists
if [ ! -d "$DEPLOY_PATH" ]; then
    echo -e "${RED}❌ ERROR: Deploy path not found: $DEPLOY_PATH${NC}"
    exit 1
fi

# Check if assets directory exists
if [ ! -d "$ASSETS_PATH" ]; then
    echo -e "${RED}❌ ERROR: Assets directory not found: $ASSETS_PATH${NC}"
    exit 1
fi

# Find CSS files
CSS_FILES=$(find "$ASSETS_PATH" -name "*.css" 2>/dev/null)
if [ -z "$CSS_FILES" ]; then
    echo -e "${RED}❌ ERROR: No CSS files found in $ASSETS_PATH${NC}"
    exit 1
fi

echo "Found CSS files:"
for f in $CSS_FILES; do
    SIZE=$(stat -c%s "$f" 2>/dev/null || stat -f%z "$f" 2>/dev/null)
    SIZE_KB=$((SIZE / 1024))
    echo "  📄 $(basename $f) - ${SIZE_KB}KB"
done
echo ""

# Required selectors to check
REQUIRED_SELECTORS=(
    ".miniverse-editor"
    ".editor-header"
    ".editor-steps"
    ".step-indicator"
    ".type-card"
    ".content-section"
    ".config-form"
    ".test-panel"
    ".editor-footer"
    ".nav-btn"
    ".miniverse-sidebar"
    ".miniverse-chat"
    ".miniverse-item"
    ".miniverse-conversations"
    ".miniverse-conversation-item"
)

ERRORS=0
FOUND=0

echo "Checking required selectors..."
echo ""

for selector in "${REQUIRED_SELECTORS[@]}"; do
    if grep -q "$selector" $CSS_FILES 2>/dev/null; then
        echo -e "  ${GREEN}✓${NC} $selector"
        FOUND=$((FOUND + 1))
    else
        echo -e "  ${RED}✗${NC} $selector - MISSING!"
        ERRORS=$((ERRORS + 1))
    fi
done

echo ""

# Check CSS variables
echo "Checking CSS variables..."
echo ""

REQUIRED_VARS=(
    "--bg-primary"
    "--bg-secondary"
    "--accent-color"
    "--text-primary"
)

for var in "${REQUIRED_VARS[@]}"; do
    if grep -q "$var" $CSS_FILES 2>/dev/null; then
        echo -e "  ${GREEN}✓${NC} $var"
    else
        echo -e "  ${YELLOW}⚠${NC} $var - not found (may be OK if inherited)"
    fi
done

echo ""

# Check index.html references correct assets
if [ -f "$DEPLOY_PATH/index.html" ]; then
    echo "Checking index.html..."
    CSS_REF=$(grep -o 'href="/assets/index-[^"]*\.css"' "$DEPLOY_PATH/index.html" | head -1)
    if [ -n "$CSS_REF" ]; then
        CSS_FILENAME=$(echo "$CSS_REF" | grep -o 'index-[^"]*\.css')
        if [ -f "$ASSETS_PATH/$CSS_FILENAME" ]; then
            echo -e "  ${GREEN}✓${NC} index.html references existing CSS: $CSS_FILENAME"
        else
            echo -e "  ${RED}✗${NC} index.html references missing CSS: $CSS_FILENAME"
            ((ERRORS++))
        fi
    fi
fi

echo ""

# Final result
if [ $ERRORS -gt 0 ]; then
    echo -e "${RED}❌ VALIDATION FAILED: $ERRORS error(s) found${NC}"
    echo ""
    echo "To fix this issue:"
    echo "  1. Run: npm run build:verified"
    echo "  2. Redeploy the dist folder"
    echo ""
    exit 1
else
    echo -e "${GREEN}✅ VALIDATION PASSED: All $FOUND required selectors found${NC}"
    echo ""
    echo "🎉 Deployment is valid!"
    echo ""
    exit 0
fi

