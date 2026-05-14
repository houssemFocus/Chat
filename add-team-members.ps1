# Add team members to Attijari AI project
$JIRA_BASE_URL = "https://focus-corporation-team-n5wkt1aw.atlassian.net"
$JIRA_EMAIL = "houssem.mezzi@focus-corporation.com"
$JIRA_API_TOKEN = "***REMOVED***"
$PROJECT_KEY = "ATJAI"

$teamEmails = @(
    "jrad.houssem@attijaribank.com.tn",
    "azer.ouhibi@attijaribank.com.tn",
    "mariem.dahmoun@focus-corporation.com",
    "aymen.chakhari@focus-corporation.com",
    "soumaya.douggi@focus-corporation.com"
)

function Get-Headers {
    $pair = "$($JIRA_EMAIL):$($JIRA_API_TOKEN)"
    $bytes = [System.Text.Encoding]::ASCII.GetBytes($pair)
    $base64 = [System.Convert]::ToBase64String($bytes)
    return @{ "Authorization" = "Basic $base64"; "Content-Type" = "application/json; charset=utf-8"; "Accept" = "application/json" }
}

Write-Host "`n=== ADDING TEAM MEMBERS TO PROJECT ===" -ForegroundColor Cyan

# Get project roles
Write-Host "`n[1/3] Getting project roles..." -ForegroundColor Yellow
try {
    $roles = Invoke-RestMethod -Uri "$JIRA_BASE_URL/rest/api/3/project/$PROJECT_KEY/role" -Method GET -Headers (Get-Headers)
    Write-Host "   Available roles:" -ForegroundColor Green
    $roles.PSObject.Properties | ForEach-Object { Write-Host "   - $($_.Name): $($_.Value)" -ForegroundColor White }
} catch {
    Write-Host "   Error: $($_.Exception.Message)" -ForegroundColor Red
}

# Find account IDs for team members
Write-Host "`n[2/3] Finding team member accounts..." -ForegroundColor Yellow
$accountIds = @()

foreach ($email in $teamEmails) {
    try {
        $users = Invoke-RestMethod -Uri "$JIRA_BASE_URL/rest/api/3/user/search?query=$email" -Method GET -Headers (Get-Headers)
        if ($users.Count -gt 0) {
            $user = $users[0]
            $accountIds += @{ email = $email; accountId = $user.accountId; name = $user.displayName }
            Write-Host "   + Found: $($user.displayName) ($email)" -ForegroundColor Green
        } else {
            Write-Host "   ~ Not found: $email (needs invitation)" -ForegroundColor Yellow
        }
    } catch {
        Write-Host "   x Error searching: $email" -ForegroundColor Red
    }
}

# Add members to project role (Member/Developer)
Write-Host "`n[3/3] Adding members to project..." -ForegroundColor Yellow

# Get the Member or Developers role ID
$memberRoleUrl = $null
try {
    $roles = Invoke-RestMethod -Uri "$JIRA_BASE_URL/rest/api/3/project/$PROJECT_KEY/role" -Method GET -Headers (Get-Headers)
    # Try to find Member, Developer, or Team role
    foreach ($prop in $roles.PSObject.Properties) {
        if ($prop.Name -match "Member|Developer|Team") {
            $memberRoleUrl = $prop.Value
            Write-Host "   Using role: $($prop.Name)" -ForegroundColor Green
            break
        }
    }
    # If not found, use first available role
    if (-not $memberRoleUrl -and $roles.PSObject.Properties.Count -gt 0) {
        $firstRole = $roles.PSObject.Properties | Select-Object -First 1
        $memberRoleUrl = $firstRole.Value
        Write-Host "   Using role: $($firstRole.Name)" -ForegroundColor Yellow
    }
} catch {
    Write-Host "   Could not get roles" -ForegroundColor Red
}

if ($memberRoleUrl -and $accountIds.Count -gt 0) {
    $userAccountIds = $accountIds | ForEach-Object { $_.accountId }
    $roleBody = @{ user = $userAccountIds } | ConvertTo-Json
    
    try {
        Invoke-RestMethod -Uri $memberRoleUrl -Method POST -Headers (Get-Headers) -Body ([System.Text.Encoding]::UTF8.GetBytes($roleBody)) | Out-Null
        Write-Host "   Added $($userAccountIds.Count) members to project role" -ForegroundColor Green
    } catch {
        Write-Host "   Error adding to role: $($_.Exception.Message)" -ForegroundColor Yellow
        Write-Host "   Members may already have access or need manual invitation" -ForegroundColor Yellow
    }
}

Write-Host "`n=== SUMMARY ===" -ForegroundColor Cyan
Write-Host "Team members with Jira accounts:" -ForegroundColor Green
foreach ($acc in $accountIds) {
    Write-Host "   - $($acc.name) ($($acc.email))" -ForegroundColor White
}

$notFound = $teamEmails | Where-Object { $_ -notin ($accountIds | ForEach-Object { $_.email }) }
if ($notFound.Count -gt 0) {
    Write-Host "`nNeed manual invitation:" -ForegroundColor Yellow
    foreach ($email in $notFound) {
        Write-Host "   - $email" -ForegroundColor White
    }
    Write-Host "`nInvite at: $JIRA_BASE_URL/jira/people/invite" -ForegroundColor Cyan
}

Write-Host "`nView project: $JIRA_BASE_URL/jira/software/projects/$PROJECT_KEY/boards" -ForegroundColor Cyan

