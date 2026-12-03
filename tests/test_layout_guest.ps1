param([Parameter(Mandatory)][string]$WindowsFolder)
$ErrorActionPreference='Stop'
if ($env:GITHUB_ACTIONS -ne 'true' -or $env:RUNNER_ENVIRONMENT -ne 'github-hosted') {
    throw 'Use only a disposable GitHub-hosted runner.'
}
Add-Type -AssemblyName System.Windows.Forms
. (Join-Path $WindowsFolder 'maintenance.ps1')
. (Join-Path $WindowsFolder 'app_common.ps1')
. (Join-Path $WindowsFolder 'layout_runtime.ps1')
function L($En,$Ar) { $En }
$VerbosePreference='Continue'
Set-HudDesktopLayout 0.5
