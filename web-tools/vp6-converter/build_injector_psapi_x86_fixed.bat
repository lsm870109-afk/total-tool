@echo off
setlocal
cd /d "%~dp0"

rem Keep the Program Files path in a variable without parentheses.
set "PF86=%ProgramFiles(x86)%"
set "VSROOT="

for %%V in (BuildTools Community Professional Enterprise) do if exist "%PF86%\Microsoft Visual Studio\2022\%%V\VC\Auxiliary\Build\vcvarsall.bat" set "VSROOT=%PF86%\Microsoft Visual Studio\2022\%%V"

if not defined VSROOT (
    echo [ERROR] Visual Studio 2022 x86 build tools were not found.
    echo Checked: "%PF86%\Microsoft Visual Studio\2022"
    echo If Visual Studio is installed elsewhere, edit PF86 and VSROOT in this file.
    pause
    exit /b 1
)

echo [INFO] Using: "%VSROOT%"
call "%VSROOT%\VC\Auxiliary\Build\vcvarsall.bat" x86
if errorlevel 1 (
    echo [ERROR] vcvarsall.bat failed.
    pause
    exit /b 1
)

cl /nologo /W3 /EHsc /DPSAPI_VERSION=1 Inject32_PSAPI.cpp /link Psapi.lib /OUT:Inject32_PSAPI.exe
if errorlevel 1 (
    echo [ERROR] Injector build failed.
    pause
    exit /b 1
)

echo.
echo [OK] Inject32_PSAPI.exe created.
pause
