param(
    [string]$BlenderExe = ""
)

$ErrorActionPreference = "Stop"
$projectRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path

if (-not $BlenderExe) {
    $command = Get-Command blender -ErrorAction SilentlyContinue
    if ($command) {
        $BlenderExe = $command.Source
    }
}

if (-not $BlenderExe) {
    $portableCandidates = @(
        (Join-Path $env:LOCALAPPDATA "Programs\BlenderPortable52\blender-5.2.0-windows-x64\blender.exe"),
        (Join-Path $env:LOCALAPPDATA "CodexTools\Blender5.2\portable\blender-5.2.0-windows-x64\blender.exe")
    )
    foreach ($portable in $portableCandidates) {
        if (Test-Path -LiteralPath $portable) {
            $BlenderExe = $portable
            break
        }
    }
}

if (-not $BlenderExe -or -not (Test-Path -LiteralPath $BlenderExe)) {
    throw "Blender was not found. Pass the absolute blender.exe path with -BlenderExe."
}

$generators = @(
    "generate_assets.py",
    "generate_hero_props.py",
    "generate_bakery.py",
    "audit_character_assets.py"
)

foreach ($generator in $generators) {
    $scriptPath = Join-Path $PSScriptRoot $generator
    if (-not (Test-Path -LiteralPath $scriptPath)) {
        continue
    }
    Write-Host "Generating authored asset set: $generator"
    & $BlenderExe --background --factory-startup --python $scriptPath -- $projectRoot
    if ($LASTEXITCODE -ne 0) {
        throw "Blender asset generation failed for $generator (exit code: $LASTEXITCODE)."
    }
}

Write-Host "Updated Blender assets: $projectRoot\public\models"
