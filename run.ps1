$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
$env:PYTHONIOENCODING = "utf-8"

$py = $null
foreach ($item in @(
    (Join-Path $PSScriptRoot ".venv\Scripts\python.exe"),
    "C:\python\python.exe"
)) {
    if (Test-Path $item) { $py = $item; break }
}
if (-not $py) {
    foreach ($name in @("py", "python3", "python")) {
        $cmd = Get-Command $name -ErrorAction SilentlyContinue
        if ($cmd -and $cmd.Source -and ($cmd.Source -notmatch "\\WindowsApps\\")) {
            $py = $cmd.Source
            break
        }
    }
}
if (-not $py) {
    Write-Error "Python 3 не найден"
    exit 1
}

if ($args.Count -eq 0) {
    & $py -B run_tests.py
} elseif ($args.Count -eq 1 -and "$($args[0])" -match "^\d{1,2}$") {
    & $py -B run_tests.py $args[0]
} else {
    & $py -B @args
}
exit $LASTEXITCODE
