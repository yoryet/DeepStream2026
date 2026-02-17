@echo off
echo === MODO DEDEPURACION: FaceSearchPro ===
echo Ejecutando la aplicacion y esperando al final para ver errores...
echo.

cd dist\FaceSearchPro
FaceSearchPro.exe

echo.
echo ===========================================
echo La aplicacion se ha cerrado.
echo Si hubo un error, deberia aparecer arriba.
echo ===========================================
pause
