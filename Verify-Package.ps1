[CmdletBinding()]
param()
$ErrorActionPreference = 'Stop'
$manifestPath = Join-Path $PSScriptRoot 'MANIFEST.json'
$manifest = Get-Content -LiteralPath $manifestPath -Raw -Encoding UTF8 | ConvertFrom-Json
$packageRoot = [IO.Path]::GetFullPath($PSScriptRoot).TrimEnd('\')
$failures = @()
foreach ($item in $manifest.files) {
    $path = [IO.Path]::GetFullPath((Join-Path $packageRoot $item.path))
    if (-not $path.StartsWith($packageRoot + '\', [StringComparison]::OrdinalIgnoreCase)) {
        throw "Manifest path escapes package: $($item.path)"
    }
    if (-not (Test-Path -LiteralPath $path -PathType Leaf)) {
        $failures += "Missing: $($item.path)"
        continue
    }
    $actual = (Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash.ToLowerInvariant()
    if ($actual -ne $item.sha256) { $failures += "Hash mismatch: $($item.path)" }
}
if ($failures.Count -gt 0) { throw ($failures -join [Environment]::NewLine) }
Write-Host "Package verified: $($manifest.files.Count) files; $($manifest.distribution_id)"
Write-Host 'This verifies file integrity. It does not replace SolidWorks environment and model validation.'
