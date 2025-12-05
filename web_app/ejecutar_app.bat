@echo off
REM Script para ejecutar la aplicación web de dispositivos en tiempo real

echo ================================================
echo INICIANDO APLICACION WEB - DISPOSITIVOS EN TIEMPO REAL
echo ================================================
echo.

REM Activar entorno virtual
echo [1/3] Activando entorno virtual...
call ..\env_spark\Scripts\activate

REM Verificar instalación de dependencias
echo [2/3] Verificando dependencias...
pip install -r requirements.txt --quiet

REM Ejecutar servidor
echo [3/3] Iniciando servidor Flask + WebSocket...
echo.
echo ================================================
echo   Aplicacion disponible en: http://localhost:5000
echo   Presiona Ctrl+C para detener el servidor
echo ================================================
echo.

cd backend
python app.py

pause
