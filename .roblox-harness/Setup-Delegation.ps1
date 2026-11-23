#Requires -Version 5.1
[CmdletBinding()]
param()
$ErrorActionPreference = 'Stop'
if (-not (Get-Command hermes -ErrorAction SilentlyContinue)) { throw 'Hermes no encontrado en PATH.' }
Write-Host 'El plugin advanced-delegation requiere Hermes >= 0.22.5. Verifica: hermes --version'
& hermes --version
Write-Host 'Instalando plugin desde el catalogo oficial (puede requerir red)...'
& hermes plugins install advanced-delegation
if ($LASTEXITCODE -ne 0) { throw 'No se pudo instalar advanced-delegation. Actualiza Hermes antes de continuar.' }
Write-Host "Configura Model routes: fast / balanced / deep, solo con proveedores ya autenticados y cuyo costo aceptes."
Write-Host 'Si solo tienes Claude, puedes usar el mismo modelo para todas las rutas; no implica nuevas suscripciones.'
& hermes delegation config
if ($LASTEXITCODE -ne 0) { throw 'No se pudo configurar la delegacion.' }
Write-Host 'Reinicia Hermes para que la configuracion se aplique a una sesion nueva.'
