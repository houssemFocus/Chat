# Quick runner script - auto-confirms
$ErrorActionPreference = "Continue"

# Source the main script content but override the confirmation
. .\push-to-jira.ps1 *>&1 | ForEach-Object {
    if ($_ -match "Do you want to push") {
        # Auto-confirm
        "y"
    }
    $_
}

