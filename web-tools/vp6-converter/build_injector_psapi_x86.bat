@echo off
setlocal
set "VSROOT=%ProgramFiles(x86)%\Microsoft Visual Studio\2022\BuildTools"
if not exist "%VSROOT%\VC\Auxiliary\Build\vcvarsall.bat" (
  echo [ERROR] Visual Studio 2022 Build Tools not found at:
  echo %VSROOT%
  echo If you use Visual Studio Community or Professional, edit VSROOT in this file.
  pause
  exit /b 1
)
call "%VSROOT%\VC\Auxiliary\Build\vcvarsall.bat" x86
if errorlevel 1 goto :fail

cl /nologo /W3 /EHsc /DPSAPI_VERSION=1 Inject32_PSAPI.cpp /link Psapi.lib /OUT:Inject32_PSAPI.exe
if errorlevel 1 goto :fail

echo.
echo [OK] Built 32-bit PSAPI injector: Inject32_PSAPI.exe
echo This is a separate test build. Original Inject32.cpp and Inject32.exe are untouched.
pause
exit /b 0

:fail
echo [ERROR] Build failed. Keep the full output for troubleshooting.
pause
exit /b 1
