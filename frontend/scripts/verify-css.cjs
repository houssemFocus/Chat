#!/usr/bin/env node
/**
 * CSS Build Verification Script
 * 
 * This script verifies that all required CSS styles are present in the build.
 * Run this after `npm run build` to ensure no styles are missing.
 * 
 * Usage: node scripts/verify-css.js [dist-path]
 */

const fs = require('fs');
const path = require('path');

// Required CSS selectors that must be present in the build
const REQUIRED_SELECTORS = [
  // Core app styles
  '.app',
  '.sidebar',
  '.chat-container',
  
  // MiniVerse Editor styles - CRITICAL
  '.miniverse-editor',
  '.editor-header',
  '.editor-steps',
  '.step-indicator',
  '.step-content',
  '.type-card',
  '.type-grid',
  '.content-section',
  '.content-item',
  '.config-form',
  '.test-panel',
  '.editor-footer',
  '.nav-btn',
  
  // MiniVerse general styles
  '.miniverse-sidebar',
  '.miniverse-chat',
  '.miniverse-item',
  '.miniverse-chat-header',
  '.miniverse-conversation-item',
  '.miniverse-conversations',

  // Common utility classes
  '.spinning',
  '.loading-spinner',
];

// Color variables that must be defined
const REQUIRED_CSS_VARIABLES = [
  '--bg-primary',
  '--bg-secondary',
  '--bg-tertiary',
  '--text-primary',
  '--text-secondary',
  '--accent-color',
  '--border-color',
];

function findCssFiles(distPath) {
  const assetsPath = path.join(distPath, 'assets');
  if (!fs.existsSync(assetsPath)) {
    return [];
  }
  return fs.readdirSync(assetsPath)
    .filter(f => f.endsWith('.css'))
    .map(f => path.join(assetsPath, f));
}

function verifyCssContent(cssContent) {
  const errors = [];
  const warnings = [];
  
  // Check for required selectors
  for (const selector of REQUIRED_SELECTORS) {
    // Escape special regex characters and create pattern
    const escapedSelector = selector.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
    const pattern = new RegExp(escapedSelector.replace(/\\/g, ''));
    
    if (!cssContent.includes(selector)) {
      errors.push(`Missing required selector: ${selector}`);
    }
  }
  
  // Check for CSS variables
  for (const variable of REQUIRED_CSS_VARIABLES) {
    if (!cssContent.includes(variable)) {
      errors.push(`Missing required CSS variable: ${variable}`);
    }
  }
  
  // Check for minification issues (very small file might indicate problem)
  if (cssContent.length < 50000) {
    warnings.push(`CSS file seems unusually small (${cssContent.length} bytes). Expected at least 50KB.`);
  }
  
  return { errors, warnings };
}

function main() {
  const distPath = process.argv[2] || path.join(__dirname, '..', 'dist');
  
  console.log('🔍 CSS Build Verification');
  console.log('========================\n');
  console.log(`Checking: ${distPath}\n`);
  
  // Check if dist exists
  if (!fs.existsSync(distPath)) {
    console.error('❌ ERROR: dist directory not found. Run `npm run build` first.');
    process.exit(1);
  }
  
  // Find CSS files
  const cssFiles = findCssFiles(distPath);
  if (cssFiles.length === 0) {
    console.error('❌ ERROR: No CSS files found in dist/assets/');
    process.exit(1);
  }
  
  console.log(`Found ${cssFiles.length} CSS file(s):\n`);
  
  let allErrors = [];
  let allWarnings = [];
  
  for (const cssFile of cssFiles) {
    const filename = path.basename(cssFile);
    console.log(`  📄 ${filename}`);
    
    const content = fs.readFileSync(cssFile, 'utf8');
    console.log(`     Size: ${(content.length / 1024).toFixed(2)} KB`);
    
    const { errors, warnings } = verifyCssContent(content);
    allErrors = allErrors.concat(errors);
    allWarnings = allWarnings.concat(warnings);
  }
  
  console.log('\n--- Results ---\n');
  
  if (allWarnings.length > 0) {
    console.log('⚠️  Warnings:');
    allWarnings.forEach(w => console.log(`   - ${w}`));
    console.log('');
  }
  
  if (allErrors.length > 0) {
    console.log('❌ Errors:');
    allErrors.forEach(e => console.log(`   - ${e}`));
    console.log(`\n❌ FAILED: ${allErrors.length} error(s) found.`);
    console.log('\nTo fix: Ensure all required CSS styles are in src/styles/App.css');
    process.exit(1);
  }
  
  console.log(`✅ PASSED: All ${REQUIRED_SELECTORS.length} required selectors found.`);
  console.log(`✅ PASSED: All ${REQUIRED_CSS_VARIABLES.length} required CSS variables found.`);
  console.log('\n🎉 CSS verification complete!\n');
  process.exit(0);
}

main();

