[CmdletBinding(SupportsShouldProcess = $true)]
param(
    [string]$Destination = (Join-Path $env:USERPROFILE '.agents\skills\solidworks-automation'),
    [string]$Python = 'python',
    [switch]$InstallDependencies,
    [switch]$RegisterCodexMcp,
    [switch]$RunPreflight
)

$ErrorActionPreference = 'Stop'
$source = Join-Path $PSScriptRoot 'solidworks-automation'
if (-not (Test-Path -LiteralPath (Join-Path $source 'SKILL.md'))) {
    throw 'Cannot find the bundled solidworks-automation folder.'
}
$source = [IO.Path]::GetFullPath($source).TrimEnd('\')
$target = [IO.Path]::GetFullPath($Destination).TrimEnd('\')
if ([String]::Equals($source, $target, [StringComparison]::OrdinalIgnoreCase)) {
    throw 'Choose an installation folder outside this extracted distribution.'
}
if ($target.StartsWith($source + '\', [StringComparison]::OrdinalIgnoreCase)) {
    throw 'The installation destination cannot be inside the source skill.'
}
if (Test-Path -LiteralPath $target) {
    throw "Destination already exists: $target. Keep your current skill; choose another destination or back it up and move it yourself. This installer never overwrites an existing skill."
}

# Resolve and check optional tools before copying files or changing configuration.
$pythonExecutable = $null
if ($InstallDependencies -or $RegisterCodexMcp -or $RunPreflight) {
    $pythonExecutable = (Get-Command $Python -ErrorAction Stop).Source
    & $pythonExecutable -c 'import sys; assert sys.version_info >= (3,10), "Python 3.10+ is required for a new installation"'
    if ($LASTEXITCODE -ne 0) { throw 'Python version check failed.' }
}
if ($RegisterCodexMcp) {
    $null = Get-Command codex -ErrorAction Stop
    $oldPreference = $ErrorActionPreference
    try {
        $ErrorActionPreference = 'Continue'
        $null = & codex mcp get solidworks 2>$null
        $existingMcp = ($LASTEXITCODE -eq 0)
    } finally { $ErrorActionPreference = $oldPreference }
    if ($existingMcp) {
        throw 'A solidworks MCP entry already exists. Inspect that entry before registering this copy; no configuration was changed.'
    }
}

if ($PSCmdlet.ShouldProcess($target, 'Install this bundled optimized skill (no GitHub download)')) {
    $parent = Split-Path -Parent $target
    $null = New-Item -ItemType Directory -Path $parent -Force
    Copy-Item -LiteralPath $source -Destination $target -Recurse
    Write-Host "Installed skill: $target"
    Write-Host "Skill entry: $(Join-Path $target 'SKILL.md')"
    if ($InstallDependencies) {
        & $pythonExecutable -m pip install -r (Join-Path $target 'requirements.txt')
        if ($LASTEXITCODE -ne 0) { throw "Dependency installation failed. The copied skill remains at $target; fix the Python environment without reinstalling the skill." }
    }
    if ($RunPreflight) {
        & $pythonExecutable (Join-Path $target 'scripts\sw_preflight.py')
        if ($LASTEXITCODE -ne 0) { throw 'SolidWorks preflight failed. The installed files have been preserved.' }
    }
    if ($RegisterCodexMcp) {
        & powershell.exe -NoProfile -ExecutionPolicy Bypass -File (Join-Path $target 'mcp-server\register_codex_mcp.ps1') -Python $pythonExecutable
        if ($LASTEXITCODE -ne 0) { throw 'Codex MCP registration failed. Inspect its output; the skill was preserved.' }
    }
    Write-Host 'Reload your AI client and ask it to read the installed SKILL.md.'
}
