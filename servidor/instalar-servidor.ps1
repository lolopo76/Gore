# Instala el servidor de la Cartera DIPIR en este PC (Windows) como servicio.
# Ejecutar en PowerShell como administrador, desde la carpeta descomprimida del paquete:
#   powershell -ExecutionPolicy Bypass -File .\servidor\instalar-servidor.ps1 -Carpeta "C:\...\Control Cartera Maipo" -Correo tu@gobiernosantiago.cl
param(
  [Parameter(Mandatory = $true)][string]$Carpeta,
  [Parameter(Mandatory = $true)][string]$Correo,
  [string]$Destino = "C:\CarteraDIPIR"
)
$ErrorActionPreference = "Stop"

if (-not (Test-Path $Carpeta)) { throw "No existe la carpeta $Carpeta" }

# 1. Python y librerías para leer las planillas
$python = (Get-Command python -ErrorAction SilentlyContinue).Source
if (-not $python) { throw "Falta Python 3. Instálalo desde https://www.python.org (marca 'Add python.exe to PATH') y vuelve a correr este script." }
& $python -m pip install --quiet --upgrade xlrd openpyxl

# 2. Copiar el programa
$origen = Split-Path -Parent $PSScriptRoot
New-Item -ItemType Directory -Force -Path $Destino | Out-Null
Copy-Item -Recurse -Force (Join-Path $origen "servidor") $Destino
Copy-Item -Recurse -Force (Join-Path $origen "panel") $Destino
$exe = Join-Path $Destino "servidor\cartera-servidor.exe"
$datos = Join-Path $Destino "datos"

# 3. Base de datos y cuenta de superusuario (solo se usa desde este PC)
& $exe migrate up --dir $datos
$clave = -join ((48..57) + (65..90) + (97..122) | Get-Random -Count 24 | ForEach-Object { [char]$_ })
& $exe superuser upsert $Correo $clave --dir $datos
Write-Host ""
Write-Host "Clave de superusuario (guárdala en un lugar seguro; sirve para http://127.0.0.1:8090/_/ en este PC):" -ForegroundColor Yellow
Write-Host "  $clave"
Write-Host ""

# 4. Servicio que arranca con Windows y vigila la carpeta
& $exe servicio instalar --dir $datos --carpeta $Carpeta --python $python
& $exe servicio estado --dir $datos

# 5. Tu cuenta de administrador para la app (perfil admin, acceso a todo)
Start-Sleep -Seconds 4
$api = "http://127.0.0.1:8090/api"
$su = Invoke-RestMethod -Method Post -Uri "$api/collections/_superusers/auth-with-password" -ContentType "application/json" `
  -Body (@{ identity = $Correo; password = $clave } | ConvertTo-Json)
$claveApp = -join ((48..57) + (65..90) + (97..122) | Get-Random -Count 16 | ForEach-Object { [char]$_ })
Invoke-RestMethod -Method Post -Uri "$api/collections/users/records" -ContentType "application/json" -Headers @{ Authorization = $su.token } `
  -Body (@{ email = $Correo; password = $claveApp; passwordConfirm = $claveApp; rol = "admin"; activo = $true; verified = $true; name = "Administrador" } | ConvertTo-Json) | Out-Null
Write-Host "Tu clave para entrar a la app como administrador: $claveApp" -ForegroundColor Yellow
Write-Host "Antes de entrar, configura el correo saliente (SMTP) en http://127.0.0.1:8090/_/ > Settings > Mail settings:"
Write-Host "el administrador recibe un código por correo en cada ingreso."

Write-Host ""
Write-Host "Listo. El servidor corre en http://127.0.0.1:8090 y se inicia solo con el PC." -ForegroundColor Green
Write-Host "Siguiente paso: el túnel de Cloudflare (ver INSTALAR.md)."
