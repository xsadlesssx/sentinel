<#
.SYNOPSIS
Löscht abgelaufene Hinweise aller Mandanten. Für die Aufgabenplanung gedacht.

.DESCRIPTION
Liest Zugangsdaten aus einer Datei außerhalb des Repos (Zeilen KEY=VALUE, Kommentare mit #).
Die Datei enthält Secrets und darf nie ins Repo. Der Lauf endet mit 1, wenn ein Clip nicht
gelöscht werden konnte.

.PARAMETER EnvFile
Pfad zur Datei mit SENTINEL_DATABASE_URL, SENTINEL_S3_* und SENTINEL_CLIP_KEY.

.EXAMPLE
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\aufbewahrung.ps1 -EnvFile D:\Betrieb\sentinel-aufbewahrung.env
#>
param([Parameter(Mandatory = $true)][string]$EnvFile)

$ErrorActionPreference = "Stop"
Get-Content -LiteralPath $EnvFile | ForEach-Object {
    $line = $_.Trim()
    if ($line -eq "" -or $line.StartsWith("#")) { return }
    $parts = $line -split "=", 2
    if ($parts.Count -eq 2) {
        [Environment]::SetEnvironmentVariable($parts[0].Trim(), $parts[1].Trim(), "Process")
    }
}
Set-Location -LiteralPath (Join-Path $PSScriptRoot "..")
& uv run python -m app.jobs.cli aufbewahrung --alle
exit $LASTEXITCODE
