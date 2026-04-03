$ErrorActionPreference = 'Stop'

$repoRoot = Split-Path -Parent $PSScriptRoot
$specPath = Join-Path $repoRoot 'tools\pyinstaller\asa-server-manager.spec'
$venvPython = Join-Path $repoRoot '.venv\Scripts\python.exe'
$distPath = Join-Path $repoRoot 'dist'
$workPath = Join-Path $repoRoot 'build'

if (!(Test-Path $specPath)) {
    throw "Missing spec file: $specPath"
}

$pythonCommand = $null
$pythonPrefixArgs = @()

if (Test-Path $venvPython) {
    $pythonCommand = $venvPython
}
elseif (Get-Command python -ErrorAction SilentlyContinue) {
    $pythonCommand = 'python'
}
elseif (Get-Command py -ErrorAction SilentlyContinue) {
    $pythonCommand = 'py'
    $pythonPrefixArgs = @('-3')
}
else {
    throw 'Python was not found. Activate a virtual environment or install Python first.'
}

Push-Location $repoRoot
try {
    & $pythonCommand @pythonPrefixArgs -m PyInstaller --noconfirm --clean --distpath $distPath --workpath $workPath $specPath
}
finally {
    Pop-Location
}