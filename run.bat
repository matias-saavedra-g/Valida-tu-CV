@echo off
REM run.bat - Valida tu CV (Windows)
REM Revisa Python y las dependencias, ofrece instalarlas, inicia app.py y,
REM si quieres, abre la aplicacion en tu navegador predeterminado.
REM
REM Uso: run.bat [/y] [/nobrowser] [/port N] [/novenv] [/check]
REM   /y           responde "si" a todo (modo no interactivo)
REM   /nobrowser   no abre el navegador
REM   /port N      puerto del servidor (por defecto 5000)
REM   /novenv      usa el Python del sistema en vez de .venv
REM   /check       solo revisa las dependencias y sale
REM
REM Desarrollado por Matias Ignacio Saavedra Guerra - Industrias MT
REM https://industriasmt.cl

setlocal EnableExtensions EnableDelayedExpansion
chcp 65001 >nul
cd /d "%~dp0"

set "YES=0"
set "BROWSER=ask"
set "PORT=5000"
set "USE_VENV=1"
set "CHECK_ONLY=0"

:parse
if "%~1"=="" goto :parsed
if /i "%~1"=="/y" set "YES=1"
if /i "%~1"=="-y" set "YES=1"
if /i "%~1"=="--yes" set "YES=1"
if /i "%~1"=="/nobrowser" set "BROWSER=no"
if /i "%~1"=="--no-browser" set "BROWSER=no"
if /i "%~1"=="/novenv" set "USE_VENV=0"
if /i "%~1"=="--no-venv" set "USE_VENV=0"
if /i "%~1"=="/check" set "CHECK_ONLY=1"
if /i "%~1"=="--check" set "CHECK_ONLY=1"
if /i "%~1"=="/port" (set "PORT=%~2" & shift)
if /i "%~1"=="--port" (set "PORT=%~2" & shift)
if /i "%~1"=="/?" goto :help
if /i "%~1"=="--help" goto :help
shift
goto :parse

:help
echo Uso: run.bat [/y] [/nobrowser] [/port N] [/novenv] [/check]
exit /b 0

:parsed
echo.
echo Valida tu CV - linter de CVs en PDF
echo Industrias MT · Matías Ignacio Saavedra Guerra · https://industriasmt.cl
echo.

REM ---------------------------------------------------------------- 1. Python
echo 1. Python
set "SYS_PY="
where py >nul 2>&1 && (
    py -3 -c "import sys; sys.exit(0 if sys.version_info >= (3, 9) else 1)" >nul 2>&1 && set "SYS_PY=py -3"
)
if not defined SYS_PY (
    where python >nul 2>&1 && (
        python -c "import sys; sys.exit(0 if sys.version_info >= (3, 9) else 1)" >nul 2>&1 && set "SYS_PY=python"
    )
)
if not defined SYS_PY (
    echo   [X] No se encontro Python 3.9 o superior.
    echo       Descargalo desde https://www.python.org/downloads/ y marca "Add python.exe to PATH".
    goto :fail
)
for /f "delims=" %%v in ('%SYS_PY% --version 2^>^&1') do echo   [OK] %%v

REM ------------------------------------------------------- 2. Entorno virtual
echo.
echo 2. Entorno virtual
set "PY=%SYS_PY%"
set "IN_VENV=0"
if "%USE_VENV%"=="0" (
    echo   [!] Se usara el Python del sistema ^(/novenv^).
    goto :deps
)
if exist ".venv\Scripts\python.exe" (
    set "PY=.venv\Scripts\python.exe"
    set "IN_VENV=1"
    echo   [OK] Usando .venv existente
    goto :deps
)
if "%CHECK_ONLY%"=="1" (
    echo   [!] No existe .venv; se revisa el Python del sistema.
    goto :deps
)
call :ask "¿Crear un entorno virtual en .venv? (recomendado)"
if errorlevel 1 (
    echo   [!] Se usara el Python del sistema.
    goto :deps
)
%SYS_PY% -m venv .venv
if exist ".venv\Scripts\python.exe" (
    set "PY=.venv\Scripts\python.exe"
    set "IN_VENV=1"
    echo   [OK] Entorno virtual creado en .venv
) else (
    echo   [X] No se pudo crear .venv; se usara el Python del sistema.
)

REM ---------------------------------------------------------- 3. Dependencias
:deps
echo.
echo 3. Dependencias
call :checkdeps
set /a MISSING_ALL=MISSING_REQ+MISSING_OPT
if "%CHECK_ONLY%"=="1" goto :checkexit
if %MISSING_ALL% GTR 0 (
    echo.
    call :ask "¿Instalar las dependencias faltantes desde requirements.txt?"
    if not errorlevel 1 (
        if "!IN_VENV!"=="1" (
            !PY! -m pip install -r requirements.txt
        ) else (
            !PY! -m pip install --user -r requirements.txt
        )
        if errorlevel 1 (
            echo   [X] La instalacion fallo.
            goto :fail
        )
        echo.
        call :checkdeps
    )
)
if %MISSING_REQ% GTR 0 (
    echo   [X] Faltan dependencias requeridas; no se puede iniciar la aplicacion.
    echo       Instalalas con: %PY% -m pip install -r requirements.txt
    goto :fail
)

REM -------------------------------------------------------------- 4. Iniciar
echo.
echo 4. Iniciar
set "OPEN_FLAG="
if "%BROWSER%"=="ask" (
    call :ask "¿Abrir la aplicación en tu navegador predeterminado?"
    if not errorlevel 1 set "OPEN_FLAG=--open"
)
echo.
%PY% app.py --port %PORT% %OPEN_FLAG%
set "RC=%ERRORLEVEL%"
endlocal & exit /b %RC%

:checkexit
if %MISSING_REQ% GTR 0 (endlocal & exit /b 1)
endlocal & exit /b 0

:fail
echo.
if "%YES%"=="0" pause
endlocal & exit /b 1

REM ================================================================ Funciones
REM :ask "pregunta"  -> errorlevel 0 = si (por defecto), 1 = no
:ask
if "%YES%"=="1" exit /b 0
set "ANS="
set /p "ANS=  %~1 [S/n] "
if /i "!ANS:~0,1!"=="n" exit /b 1
exit /b 0

REM :checkdeps -> MISSING_REQ, MISSING_OPT
:checkdeps
set /a MISSING_REQ=0
set /a MISSING_OPT=0
call :dep flask flask req
call :dep pdfplumber pdfplumber req
call :dep pypdf pypdf req
call :dep spellchecker pyspellchecker opt
exit /b 0

REM :dep modulo paquete req^|opt
:dep
set "VER="
for /f "usebackq delims=" %%v in (`%PY% -c "import importlib.metadata as m; import %~1; print(m.version('%~2'))" 2^>nul`) do set "VER=%%v"
if defined VER (
    echo   [OK] %~2 !VER!
    exit /b 0
)
if "%~3"=="req" (
    echo   [X] %~2 - no instalada ^(requerida^)
    set /a MISSING_REQ+=1
) else (
    echo   [!] %~2 - no instalada ^(opcional: ortografia^)
    set /a MISSING_OPT+=1
)
exit /b 0
