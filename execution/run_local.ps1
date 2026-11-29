param(
    [int]$SpecialistEpisodes = 16,
    [int]$AblationEpisodes = 64,
    [string]$Output = '',
    [switch]$IncludeOfficial
)
$ErrorActionPreference = 'Stop'
$executionPython = Join-Path $env:USERPROFILE '.cache/chip-refinement-reproduction/.venv/Scripts/python.exe'
$executionSource = Join-Path $env:USERPROFILE '.cache/chip-refinement-reproduction/macro-regulator'
if (-not (Test-Path -LiteralPath $executionPython)) { throw 'Run reproduction/run_local.ps1 -Setup first, or install execution/requirements.txt in a separate environment.' }
$env:PYTHONHASHSEED = '3'
$env:PYTHONUNBUFFERED = '1'
& $executionPython (Join-Path $PSScriptRoot 'tools/preflight.py')
if ($LASTEXITCODE -ne 0) { throw 'Preflight failed' }
& $executionPython -m unittest discover -s $PSScriptRoot -p test_execution.py -v
if ($LASTEXITCODE -ne 0) { throw 'Tests failed' }
if (-not $Output) { $Output = Join-Path $PSScriptRoot 'results/cpu_pilot' }
& $executionPython (Join-Path $PSScriptRoot 'run_experiments.py') --output $Output --specialist-episodes $SpecialistEpisodes --ablation-episodes $AblationEpisodes
if ($LASTEXITCODE -ne 0) { throw 'Pilot failed' }
& $executionPython (Join-Path $PSScriptRoot 'tools/validate_saved.py') --input $Output
if ($LASTEXITCODE -ne 0) { throw 'Saved-placement validation failed' }
if ($IncludeOfficial) {
    $executionRepro = Join-Path (Split-Path -Parent $PSScriptRoot) 'reproduction'
    $executionOfficial = Join-Path $PSScriptRoot 'results/official_superblue18_seed3'
    & $executionPython (Join-Path $executionRepro 'real_circuit_component.py') --source $executionSource --output-dir $executionOfficial --canvas-mode native
    if ($LASTEXITCODE -ne 0) { throw 'Official component run failed' }
    & $executionPython (Join-Path $executionRepro 'audit_macro_hpwl.py') --source $executionSource --artifact-dir $executionOfficial
    if ($LASTEXITCODE -ne 0) { throw 'Metric audit failed' }
}
& $executionPython (Join-Path $PSScriptRoot 'tools/summarize.py') --input $Output
if ($LASTEXITCODE -ne 0) { throw 'Summary failed' }
