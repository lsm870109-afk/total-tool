@echo off
chcp 65001 >nul
cd /d "%~dp0"
where py >nul 2>nul
if not errorlevel 1 (
  py -3 server.py
  pause
  exit /b
)
where python >nul 2>nul
if errorlevel 1 (
  echo Python 3.10 or later is required. Run setup.bat or install it from https://www.python.org/downloads/
  pause
  exit /b 1
)
if not exist "tools\nihav-encoder.exe" (
  echo NihAV encoder is missing. Run setup.bat first.
  pause
  exit /b 1
)
if not exist "tools\ffmpeg\bin\ffmpeg.exe" (
  echo FFmpeg is missing. Run setup.bat first.
  pause
  exit /b 1
)
set "FFMPEG=%CD%\tools\ffmpeg\bin\ffmpeg.exe"
set "FFPROBE=%CD%\tools\ffmpeg\bin\ffprobe.exe"
set "NIHAV_ENCODER=%CD%\tools\nihav-encoder.exe"
python server.py
pause
