@echo off
setlocal
set "version=0.86.1-nightly.20261225.51723782266"
set "digest=a39a7f9ed0336af5813d475959ac2c71a5756041e7bb87065214eb6449655ee4"
if not exist cua.zip (
  curl.exe -fsSL "https://github.com/trycua/cua/releases/download/nightly-cua-driver-rs-v%version%/cua-driver-rs-%version%-windows-x86_64-binary.zip" -o cua.zip || exit /b 1
)
if exist verified exit /b 1
powershell -NoProfile -NonInteractive -Command "$ErrorActionPreference='Stop'; if ((Get-FileHash cua.zip).Hash -ne '%digest%') {throw 'Digest mismatch'}; Expand-Archive cua.zip verified" || exit /b 1
if /i "%~1"=="verify" exit /b 0
set "BENCH_POPUP="
for %%i in (standard1 standard2 standard3) do call :session %%i || exit /b 1
set "BENCH_POPUP=1"
call :session popup || exit /b 1
exit /b 0

:session
.\bench.exe || exit /b 1
type result.log
move samples.csv %1.csv >nul || exit /b 1
exit /b 0
