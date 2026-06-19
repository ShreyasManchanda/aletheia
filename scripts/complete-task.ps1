param(
  [Parameter(Mandatory)]
  [string]$Task,
  [string]$Phase,
  [string]$NextTask,
  [string]$BugDescription,
  [string]$BugModule,
  [string]$Decision,
  [switch]$Yes
)

$implPath = Join-Path $PSScriptRoot ".." "IMPLEMENTATION.md" -Resolve

if (-not (Test-Path $implPath)) {
  Write-Error "IMPLEMENTATION.md not found at $implPath"
  exit 1
}

$content = Get-Content $implPath -Raw

# Mark task as done
$pattern = '- \[ \] ' + [regex]::Escape($Task)
$replacement = '- [x] ' + $Task
if ($content -match $pattern) {
  $content = $content -replace $pattern, $replacement
  Write-Host "[✓] Marked '$Task' as complete"
} else {
  Write-Warning "Could not find '- [ ] $Task' in IMPLEMENTATION.md"
}

# Update Current Phase
if ($Phase) {
  $content = $content -replace '(?<=Current Phase:\s*).*', " $Phase"
  Write-Host "[✓] Current Phase updated to '$Phase'"
}

# Update Next Task
if ($NextTask) {
  $content = $content -replace '(?<=Next Task:\s*).*', " $NextTask"
  Write-Host "[✓] Next Task updated to '$NextTask'"
}

Set-Content $implPath -Value $content

# ── Bug entry ──
if ($BugDescription -and $BugModule) {
  $bugsPath = Join-Path $PSScriptRoot ".." "BUGS.md" -Resolve
  $today = Get-Date -Format "yyyy-MM-dd"
  $entry = @"

### [$BugModule] $($BugDescription.Split('.')[0])
**Date:** $today
**Status:** Open
**Symptom:** $BugDescription
**Root cause:** (TBD - fill after investigation)
**Fix applied:** (TBD)
**Files changed:** (TBD)
**Regression risk:** (TBD)
"@
  Add-Content $bugsPath -Value $entry
  Write-Host "[✓] Bug entry added to BUGS.md"
}

# ── Decision Log entry ──
if ($Decision) {
  $today = Get-Date -Format "yyyy-MM-dd"
  $entry = "| $today | $Decision |"
  $content = Get-Content $implPath -Raw
  # Insert before the first line starting with "---" after Decisions Log header
  $content = $content -replace '(?<=---\n\n## Blockers)', "`n$entry`n"
  Set-Content $implPath -Value $content
  Write-Host "[✓] Decision logged in IMPLEMENTATION.md"
}

Write-Host "`nTask completion recorded. Run 'git add IMPLEMENTATION.md BUGS.md' to stage."
