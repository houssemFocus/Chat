#!/bin/bash
#
# CSS Backup and Restore Script
#
# This script manages backups of CSS files and can restore them if needed.
# Backups are created automatically during successful builds.
#
# Usage:
#   ./scripts/backup-restore-css.sh backup    - Create a backup of current CSS
#   ./scripts/backup-restore-css.sh restore   - Restore from latest backup
#   ./scripts/backup-restore-css.sh list      - List available backups
#   ./scripts/backup-restore-css.sh verify    - Verify current CSS has required styles
#

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
FRONTEND_DIR="$(dirname "$SCRIPT_DIR")"
CSS_SOURCE="$FRONTEND_DIR/src/styles/App.css"
BACKUP_DIR="$FRONTEND_DIR/.css-backups"

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

# Required selectors that must be present
REQUIRED_SELECTORS=(
    ".miniverse-editor"
    ".editor-header"
    ".editor-steps"
    ".step-indicator"
    ".type-card"
)

function ensure_backup_dir() {
    mkdir -p "$BACKUP_DIR"
    # Add to .gitignore if not already there
    if [ -f "$FRONTEND_DIR/.gitignore" ]; then
        if ! grep -q ".css-backups" "$FRONTEND_DIR/.gitignore"; then
            echo ".css-backups/" >> "$FRONTEND_DIR/.gitignore"
        fi
    fi
}

function verify_css() {
    local css_file="$1"
    local errors=0
    
    for selector in "${REQUIRED_SELECTORS[@]}"; do
        if ! grep -q "$selector" "$css_file" 2>/dev/null; then
            ((errors++))
        fi
    done
    
    return $errors
}

function cmd_backup() {
    ensure_backup_dir
    
    if [ ! -f "$CSS_SOURCE" ]; then
        echo -e "${RED}❌ CSS source file not found: $CSS_SOURCE${NC}"
        exit 1
    fi
    
    # Verify CSS before backing up
    if ! verify_css "$CSS_SOURCE"; then
        echo -e "${YELLOW}⚠️  Warning: CSS file is missing some required selectors${NC}"
        echo "Proceeding with backup anyway..."
    fi
    
    TIMESTAMP=$(date +%Y%m%d_%H%M%S)
    BACKUP_FILE="$BACKUP_DIR/App.css.$TIMESTAMP"
    
    cp "$CSS_SOURCE" "$BACKUP_FILE"
    
    # Get file size
    SIZE=$(stat -c%s "$BACKUP_FILE" 2>/dev/null || stat -f%z "$BACKUP_FILE" 2>/dev/null)
    SIZE_KB=$((SIZE / 1024))
    
    echo -e "${GREEN}✅ Backup created: App.css.$TIMESTAMP (${SIZE_KB}KB)${NC}"
    
    # Keep only last 10 backups
    cd "$BACKUP_DIR"
    ls -t App.css.* 2>/dev/null | tail -n +11 | xargs -r rm -f
    echo "Keeping last 10 backups."
}

function cmd_restore() {
    ensure_backup_dir
    
    LATEST=$(ls -t "$BACKUP_DIR"/App.css.* 2>/dev/null | head -1)
    
    if [ -z "$LATEST" ]; then
        echo -e "${RED}❌ No backups found in $BACKUP_DIR${NC}"
        exit 1
    fi
    
    echo "Latest backup: $(basename $LATEST)"
    
    # Verify backup has required selectors
    if ! verify_css "$LATEST"; then
        echo -e "${YELLOW}⚠️  Warning: Backup is also missing some required selectors${NC}"
        read -p "Continue with restore? (y/n) " -n 1 -r
        echo
        if [[ ! $REPLY =~ ^[Yy]$ ]]; then
            exit 1
        fi
    fi
    
    # Create backup of current before restore
    if [ -f "$CSS_SOURCE" ]; then
        cp "$CSS_SOURCE" "$CSS_SOURCE.pre-restore"
        echo "Current CSS backed up to App.css.pre-restore"
    fi
    
    cp "$LATEST" "$CSS_SOURCE"
    echo -e "${GREEN}✅ Restored from: $(basename $LATEST)${NC}"
}

function cmd_list() {
    ensure_backup_dir
    
    echo "Available CSS backups:"
    echo ""
    
    if [ -z "$(ls -A $BACKUP_DIR 2>/dev/null)" ]; then
        echo "  No backups found."
        exit 0
    fi
    
    for f in $(ls -t "$BACKUP_DIR"/App.css.* 2>/dev/null); do
        SIZE=$(stat -c%s "$f" 2>/dev/null || stat -f%z "$f" 2>/dev/null)
        SIZE_KB=$((SIZE / 1024))
        DATE=$(basename "$f" | sed 's/App.css.//')
        
        if verify_css "$f"; then
            echo -e "  ${GREEN}✓${NC} $(basename $f) - ${SIZE_KB}KB - Valid"
        else
            echo -e "  ${YELLOW}!${NC} $(basename $f) - ${SIZE_KB}KB - Missing selectors"
        fi
    done
}

function cmd_verify() {
    if [ ! -f "$CSS_SOURCE" ]; then
        echo -e "${RED}❌ CSS source file not found${NC}"
        exit 1
    fi
    
    echo "Verifying: $CSS_SOURCE"
    echo ""
    
    errors=0
    for selector in "${REQUIRED_SELECTORS[@]}"; do
        if grep -q "$selector" "$CSS_SOURCE" 2>/dev/null; then
            echo -e "  ${GREEN}✓${NC} $selector"
        else
            echo -e "  ${RED}✗${NC} $selector - MISSING"
            ((errors++))
        fi
    done
    
    echo ""
    if [ $errors -gt 0 ]; then
        echo -e "${RED}❌ FAILED: $errors missing selector(s)${NC}"
        echo "Run: ./scripts/backup-restore-css.sh restore"
        exit 1
    else
        echo -e "${GREEN}✅ All required selectors present${NC}"
    fi
}

# Main
case "${1:-}" in
    backup)  cmd_backup ;;
    restore) cmd_restore ;;
    list)    cmd_list ;;
    verify)  cmd_verify ;;
    *)
        echo "Usage: $0 {backup|restore|list|verify}"
        exit 1
        ;;
esac

