/**
 * CSS Monitor - Runtime style validation and monitoring
 * 
 * This utility monitors for missing CSS styles at runtime and provides
 * alerts when critical styling is not applied to elements.
 */

// CSS properties that indicate proper styling for critical selectors
const EXPECTED_PROPERTIES: Record<string, string[]> = {
  '.miniverse-editor': ['display', 'flex-direction'],
  '.editor-header': ['display', 'padding'],
  '.step-indicator': ['display', 'padding', 'border-radius'],
  '.type-card': ['display', 'padding', 'border'],
};

interface CssIssue {
  selector: string;
  element: Element | null;
  issue: string;
  timestamp: Date;
}

class CssMonitor {
  private issues: CssIssue[] = [];
  private isEnabled: boolean = false;
  private checkInterval: number | null = null;

  /**
   * Enable CSS monitoring
   */
  enable(): void {
    if (this.isEnabled) return;
    this.isEnabled = true;
    
    // Initial check after a short delay to allow styles to load
    setTimeout(() => this.runCheck(), 1000);
    
    // Periodic checks every 30 seconds in development
    if (import.meta.env.DEV) {
      this.checkInterval = window.setInterval(() => this.runCheck(), 30000);
    }
    
    console.log('🎨 CSS Monitor enabled');
  }

  /**
   * Disable CSS monitoring
   */
  disable(): void {
    this.isEnabled = false;
    if (this.checkInterval) {
      clearInterval(this.checkInterval);
      this.checkInterval = null;
    }
  }

  /**
   * Run a CSS validation check
   */
  runCheck(): CssIssue[] {
    this.issues = [];
    
    for (const [selector, properties] of Object.entries(EXPECTED_PROPERTIES)) {
      const element = document.querySelector(selector);
      
      if (element) {
        const styles = window.getComputedStyle(element);
        
        for (const prop of properties) {
          const value = styles.getPropertyValue(prop);
          
          // Check for unset or default values that indicate missing styles
          if (!value || value === 'none' || value === 'normal' || value === 'auto') {
            this.issues.push({
              selector,
              element,
              issue: `Property '${prop}' has unexpected value: '${value}'`,
              timestamp: new Date(),
            });
          }
        }
      }
    }
    
    // Log issues in development
    if (this.issues.length > 0 && import.meta.env.DEV) {
      console.warn('🎨 CSS Monitor: Potential styling issues detected', this.issues);
    }
    
    return this.issues;
  }

  /**
   * Check if a specific element has expected styles
   */
  checkElement(selector: string): boolean {
    const element = document.querySelector(selector);
    if (!element) return false;
    
    const styles = window.getComputedStyle(element);
    const expectedProps = EXPECTED_PROPERTIES[selector];
    
    if (!expectedProps) return true;
    
    for (const prop of expectedProps) {
      const value = styles.getPropertyValue(prop);
      if (!value || value === 'none') {
        return false;
      }
    }
    
    return true;
  }

  /**
   * Get all detected issues
   */
  getIssues(): CssIssue[] {
    return [...this.issues];
  }

  /**
   * Clear detected issues
   */
  clearIssues(): void {
    this.issues = [];
  }

  /**
   * Report issues to console with detailed information
   */
  reportIssues(): void {
    if (this.issues.length === 0) {
      console.log('✅ CSS Monitor: No styling issues detected');
      return;
    }

    console.group('🚨 CSS Monitor: Styling Issues Report');
    console.log(`Found ${this.issues.length} issue(s)`);
    
    for (const issue of this.issues) {
      console.log(`  - ${issue.selector}: ${issue.issue}`);
    }
    
    console.log('\nTo fix these issues:');
    console.log('  1. Check that src/styles/App.css contains all required styles');
    console.log('  2. Run: npm run build:verified');
    console.log('  3. Clear browser cache and refresh');
    console.groupEnd();
  }
}

// Export singleton instance
export const cssMonitor = new CssMonitor();

// Auto-enable in development mode
if (import.meta.env.DEV) {
  // Enable after DOM is ready
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', () => cssMonitor.enable());
  } else {
    cssMonitor.enable();
  }
}

