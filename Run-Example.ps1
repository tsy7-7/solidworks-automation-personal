[CmdletBinding()]
param([string]$Python = 'python', [switch]$Validate)
$ErrorActionPreference = 'Stop'
$example = Join-Path $PSScriptRoot 'solidworks-automation\examples\validated-smart-dimensions'
foreach ($stage in @('body','square','mirror','equal_holes','linear','ring','radial_seed','circular')) {
    & $Python (Join-Path $example 'build_test.py') $stage
    if ($LASTEXITCODE -ne 0) { throw "Stage failed: $stage. The generated model and checkpoint were preserved. Inspect them before continuing." }
}
if ($Validate) {
    & $Python (Join-Path $example 'validate_test.py')
    if ($LASTEXITCODE -ne 0) { throw 'Parameter propagation validation failed. Inspect the generated evidence and model.' }
}
Write-Host "Generated output: $(Join-Path $example 'generated')"
