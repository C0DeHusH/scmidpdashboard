$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
Write-Host "SCM IDP Dashboard v2.56.3 - Weekly Allocation Setup" -ForegroundColor Cyan
if (-not (Test-Path .env)) {
    @("SCM_UTC_OFFSET_HOURS='8'", "SCM_HOST='127.0.0.1'", "SCM_SERVER_THREADS='8'") | Set-Content -Encoding UTF8 .env
    Write-Host ".env created. Existing files and data are preserved."
}
Write-Host "Start with run_windows.bat. Initial startup prompts for three separate passwords for Superadmin, Admin and Warehouse."
