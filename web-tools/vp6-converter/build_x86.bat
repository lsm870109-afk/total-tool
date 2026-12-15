@echo off
setlocal
set "VSROOT=%ProgramFiles(x86)%\Microsoft Visual Studio\2022\BuildTools"
if not exist "%VSROOT%\VC\Auxiliary\Build\vcvarsall.bat" (
  echo [ERROR] Visual Studio 2022 Build Tools not found.
  pause
  exit /b 1
)
call "%VSROOT%\VC\Auxiliary\Build\vcvarsall.bat" x86
if errorlevel 1 goto :fail

cl /nologo /W3 /EHsc /LD NBA06_D3D9PresentProbe.cpp /link /OUT:NBA06_D3D9PresentProbe.dll
if errorlevel 1 goto :fail

cl /nologo /W3 /EHsc Inject32.cpp /link /OUT:Inject32.exe
if errorlevel 1 goto :fail

echo.
echo [OK] Built 32-bit probe DLL and injector.
echo Do NOT copy either file over any game or DirectX DLL.
pause
exit /b 0

:fail
echo [ERROR] Build failed. Keep the full output for troubleshooting.
pause
exit /b 1
