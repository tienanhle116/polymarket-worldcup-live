$Python = "C:\Users\Issaac Le\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe"
$Script = Join-Path $PSScriptRoot "polymarket_guarded_bot.py"

if (-not (Test-Path $Python)) {
  Write-Error "Codex bundled Python was not found at: $Python"
  exit 1
}

& $Python $Script @args
