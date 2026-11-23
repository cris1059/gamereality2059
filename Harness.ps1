#Requires -Version 5.1
[CmdletBinding()]
param([Parameter(ValueFromRemainingArguments=$true)][string[]]$HarnessArgs)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$script = Join-Path $root '.roblox-harness\harness.py'
if (Get-Command py -ErrorAction SilentlyContinue) {
    & py -3 $script --project $root @HarnessArgs
} elseif (Get-Command python -ErrorAction SilentlyContinue) {
    & python $script --project $root @HarnessArgs
} else {
    throw 'Necesitas Python 3.10+ en PATH. Instala Python y vuelve a abrir PowerShell.'
}
exit $LASTEXITCODE
