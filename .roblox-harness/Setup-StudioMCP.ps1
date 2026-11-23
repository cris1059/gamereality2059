#Requires -Version 5.1
[CmdletBinding()]
param([switch]$TestOnly)
$ErrorActionPreference = 'Stop'
if (-not (Get-Command hermes -ErrorAction SilentlyContinue)) {
    throw 'Hermes no se encuentra en PATH.'
}
if (-not $env:LOCALAPPDATA) { throw 'LOCALAPPDATA no disponible; esta version del instalador es para Windows.' }
$mcpFile = Join-Path $env:LOCALAPPDATA 'Roblox\mcp.bat'
if (-not (Test-Path -LiteralPath $mcpFile -PathType Leaf)) {
    throw "No existe $mcpFile. Abre Roblox Studio > Assistant > ... > Manage MCP Servers > Enable Studio as MCP server. Luego reinicia Studio e intenta de nuevo."
}
Write-Host "MCP oficial encontrado: $mcpFile"
if ($TestOnly) {
    & hermes mcp test Roblox_Studio
    exit $LASTEXITCODE
}
$list = (& hermes mcp list 2>&1 | Out-String)
if ($LASTEXITCODE -ne 0) { throw "Error al consultar MCP configurados: $list" }
if ($list -match '(?im)^\s*.*\bRoblox_Studio\b') {
    Write-Host 'La entrada Roblox_Studio ya existe. No se sobrescribira.'
} else {
    Write-Host 'Registrando el servidor MCP oficial de Roblox Studio en Hermes...'
    & hermes mcp add Roblox_Studio --command cmd.exe --args /c $mcpFile
    if ($LASTEXITCODE -ne 0) { throw 'Hermes no pudo registrar Studio MCP; revisa hermes mcp add --help.' }
}
Write-Host 'Verificando conexion (Roblox Studio debe estar abierto y el servidor activado)...'
& hermes mcp test Roblox_Studio
if ($LASTEXITCODE -ne 0) {
    Write-Warning 'La configuracion puede existir, pero Studio no respondio. Revisa el interruptor MCP y reinicia ambos programas.'
    exit 1
}
Write-Host 'MCP conectado. Reinicia Hermes antes de utilizar sus herramientas.'
