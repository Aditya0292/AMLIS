# AMLIS local validation runner (PowerShell equivalent to `make check`)
$ErrorActionPreference = "Stop"

function Invoke-Check {
    param([string] $Executable)

    & $Executable @args
    if ($LASTEXITCODE -ne 0) {
        exit $LASTEXITCODE
    }
}

Write-Host "==> Checking Lint & Formatting (Ruff)..." -ForegroundColor Cyan
Invoke-Check .\.venv\Scripts\ruff.exe check .
Invoke-Check .\.venv\Scripts\ruff.exe format --check .

Write-Host "==> Checking Types (Mypy)..." -ForegroundColor Cyan
Invoke-Check .\.venv\Scripts\mypy.exe

Write-Host "==> Checking Service Boundaries (Import Linter)..." -ForegroundColor Cyan
Invoke-Check .\.venv\Scripts\lint-imports.exe

Write-Host "==> Running Leakage Test Suite..." -ForegroundColor Cyan
Invoke-Check .\.venv\Scripts\pytest.exe tests/leakage

Write-Host "==> Running Full Test Suite With Coverage Gate..." -ForegroundColor Cyan
Invoke-Check .\.venv\Scripts\pytest.exe --cov=apps --cov=services --cov=libs --cov-report=term-missing --cov-fail-under=80

Write-Host "`n[PASS] All checks passed successfully!" -ForegroundColor Green
