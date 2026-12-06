$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
$Tools = Join-Path $Root "tools"
$Cache = Join-Path $Tools "cache"
$FfmpegBin = Join-Path $Tools "ffmpeg\bin"
$NihavDir = Join-Path $Tools "nihav-src"
$EncoderDir = Join-Path $NihavDir "nihav-encoder"
New-Item -ItemType Directory -Force -Path $Tools,$Cache,$FfmpegBin | Out-Null
function Say($s) { Write-Host ([Environment]::NewLine + $s) -ForegroundColor Cyan }
function Download($url,$path) { if (!(Test-Path $path)) { Invoke-WebRequest -Uri $url -OutFile $path -UseBasicParsing } }
function Find-Git {
  $g = Get-Command git.exe -ErrorAction SilentlyContinue
  if ($g) { return $g.Source }
  $p = "C:\Program Files\Git\cmd\git.exe"
  if (Test-Path $p) { return $p }
  return $null
}
try {
  Say "NBA06 EA VP6 Converter setup"
  Say "0/5 Python"
  if (!(Get-Command py.exe -ErrorAction SilentlyContinue) -and !(Get-Command python.exe -ErrorAction SilentlyContinue)) {
    if (!(Get-Command winget.exe -ErrorAction SilentlyContinue)) { throw "Install Python 3.10+ from https://www.python.org/downloads/ and rerun setup.bat." }
    & winget install --id Python.Python.3.12 -e --source winget --accept-package-agreements --accept-source-agreements
    if ($LASTEXITCODE -ne 0) { throw "Python installation failed." }
  }
  if (!(Get-Command py.exe -ErrorAction SilentlyContinue) -and !(Get-Command python.exe -ErrorAction SilentlyContinue)) { throw "Python was not detected. Restart Windows and rerun setup.bat." }
  if ($env:PROCESSOR_ARCHITECTURE -ne "AMD64" -and $env:PROCESSOR_ARCHITEW6432 -ne "AMD64") { throw "64-bit Windows is required." }

  Say "1/5 FFmpeg"
  $ffmpegExe = Join-Path $FfmpegBin "ffmpeg.exe"
  $ffprobeExe = Join-Path $FfmpegBin "ffprobe.exe"
  if (!(Test-Path $ffmpegExe) -or !(Test-Path $ffprobeExe)) {
    $zip = Join-Path $Cache "ffmpeg-release-essentials.zip"
    Download "https://www.gyan.dev/ffmpeg/builds/ffmpeg-release-essentials.zip" $zip
    $unpack = Join-Path $Cache "ffmpeg-unpack"
    if (Test-Path $unpack) { Remove-Item $unpack -Recurse -Force }
    Expand-Archive -Path $zip -DestinationPath $unpack -Force
    $ff = Get-ChildItem $unpack -Filter ffmpeg.exe -Recurse | Select-Object -First 1
    $fp = Get-ChildItem $unpack -Filter ffprobe.exe -Recurse | Select-Object -First 1
    if (!$ff -or !$fp) { throw "FFmpeg executables were not found." }
    Copy-Item $ff.FullName $FfmpegBin -Force
    Copy-Item $fp.FullName $FfmpegBin -Force
    Remove-Item $unpack -Recurse -Force
  }
  & $ffmpegExe -version | Select-Object -First 1
  if ($LASTEXITCODE -ne 0) { throw "FFmpeg verification failed." }

  Say "2/5 Git"
  $git = Find-Git
  if (!$git) {
    if (!(Get-Command winget.exe -ErrorAction SilentlyContinue)) { throw "Install Git for Windows from https://git-scm.com/download/win and rerun setup.bat." }
    & winget install --id Git.Git -e --source winget --accept-package-agreements --accept-source-agreements
    if ($LASTEXITCODE -ne 0) { throw "Git installation failed." }
    $git = Find-Git
  }
  if (!$git) { throw "Git was not detected. Rerun setup.bat after installing Git." }

  Say "3/5 Rust and C++ Build Tools"
  $cargo = Join-Path $env:USERPROFILE ".cargo\bin\cargo.exe"
  if (!(Test-Path $cargo)) {
    $rustup = Join-Path $Cache "rustup-init.exe"
    Download "https://static.rust-lang.org/rustup/dist/x86_64-pc-windows-msvc/rustup-init.exe" $rustup
    & $rustup -y --default-toolchain stable --profile minimal
    if ($LASTEXITCODE -ne 0) { throw "Rust installation failed." }
  }
  $env:PATH = (Join-Path $env:USERPROFILE ".cargo\bin") + ";" + $env:PATH
  if (!(Test-Path $cargo)) { throw "Rust not detected. Restart Windows or rerun setup.bat." }
  $pf86 = [Environment]::GetEnvironmentVariable("ProgramFiles(x86)")
  $vswhere = Join-Path $pf86 "Microsoft Visual Studio\Installer\vswhere.exe"
  $vsPath = $null
  if (Test-Path $vswhere) { $vsPath = (& $vswhere -latest -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath | Select-Object -First 1) }
  if (!$vsPath) {
    $answer = Read-Host "C++ Build Tools may need several GB. Install now? (Y/N)"
    if ($answer -match "^(Y|y)$") {
      if (!(Get-Command winget.exe -ErrorAction SilentlyContinue)) { throw "Install Visual C++ Build Tools from https://visualstudio.microsoft.com/visual-cpp-build-tools/ and select Desktop development with C++." }
      & winget install --id Microsoft.VisualStudio.2022.BuildTools -e --source winget --override "--wait --passive --add Microsoft.VisualStudio.Workload.VCTools --includeRecommended" --accept-package-agreements --accept-source-agreements
      if ($LASTEXITCODE -ne 0) { throw "C++ Build Tools installation failed." }
      if (Test-Path $vswhere) { $vsPath = (& $vswhere -latest -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath | Select-Object -First 1) }
    }
  }
  if (!$vsPath) { throw "C++ Build Tools are required. Install Desktop development with C++ and rerun setup.bat." }
  $devCmd = Join-Path $vsPath "Common7\Tools\VsDevCmd.bat"
  if (!(Test-Path $devCmd)) { throw "Visual Studio developer command file not found." }

  Say "4/5 NihAV source and build"
  $nihavBundle = Join-Path $Cache "nihav.gitbundle"
  $encoderBundle = Join-Path $Cache "nihav-encoder.gitbundle"
  Download "https://nihav.org/nihav.gitbundle" $nihavBundle
  Download "https://nihav.org/nihav-encoder.gitbundle" $encoderBundle
  if (!(Test-Path (Join-Path $NihavDir ".git"))) {
    if (Test-Path $NihavDir) { Remove-Item $NihavDir -Recurse -Force }
    & $git clone $nihavBundle $NihavDir
    if ($LASTEXITCODE -ne 0) { throw "Could not prepare NihAV source." }
  }
  if (!(Test-Path (Join-Path $EncoderDir ".git"))) {
    if (Test-Path $EncoderDir) { Remove-Item $EncoderDir -Recurse -Force }
    & $git clone $encoderBundle $EncoderDir
    if ($LASTEXITCODE -ne 0) { throw "Could not prepare nihav-encoder source." }
  }
  Push-Location $EncoderDir
  try {
    $buildCmd = 'call "' + $devCmd + '" -arch=x64 -host_arch=x64 && "' + $cargo + '" build --release'
    & cmd.exe /d /s /c $buildCmd
    if ($LASTEXITCODE -ne 0) { throw "NihAV build failed. Save the Rust/Cargo error shown above." }
  } finally { Pop-Location }
  $built = Join-Path $EncoderDir "target\release\nihav-encoder.exe"
  if (!(Test-Path $built)) { throw "nihav-encoder.exe was not produced." }
  Copy-Item $built (Join-Path $Tools "nihav-encoder.exe") -Force
  Say "Setup complete. Now run run.bat."
} catch {
  Write-Host ([Environment]::NewLine + "Setup stopped: " + $_.Exception.Message) -ForegroundColor Red
  Write-Host "Copy the error text and send it to me."
  exit 1
}
