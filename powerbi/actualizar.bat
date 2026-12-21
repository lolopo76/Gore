@echo off
REM Actualiza código y tablas de Power BI. Ejecutar con doble clic cada viernes, después de copiar
REM sistema.json y la carpeta estado del panel a data\panel\ (o de bajar los CSV a data\processed\).
cd /d "%~dp0.."
where git >nul 2>nul && git pull --ff-only
if exist "data\panel\sistema.json" (
  python powerbi\scripts\exportar_powerbi.py --sistema "data\panel\sistema.json" --estado "data\panel\estado" --salida "data\processed" --xlsx
  if errorlevel 1 ( echo. & echo HAY ERRORES DE CONTRATO: revisar antes de actualizar Power BI. & pause & exit /b 1 )
) else (
  echo No hay data\panel\sistema.json: se usan los CSV que ya estan en data\processed.
)
echo.
echo Listo. Abrir el .pbix y presionar Inicio ^> Actualizar.
pause
