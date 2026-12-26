@echo off
setlocal
set "VARIANT=%1"
set "BENCH_LOCAL=%2"
set "BENCH_POPUP="
if "%3"=="popup" set "BENCH_POPUP=1"
set "prefix=%1-%2-%3"
if exist "%prefix%.csv" exit /b 1
if not exist "%1\md_driver.dll" (
  mkdir "%1" || exit /b 1
  copy bench.exe "%1\bench.exe" >nul || exit /b 1
  copy "%1.dll" "%1\md_driver.dll" >nul || exit /b 1
)
"%1\bench.exe" || exit /b 1
move samples.csv "%prefix%.csv" >nul || exit /b 1
move resources.csv "%prefix%-usage.csv" >nul || exit /b 1
move result.log "%prefix%.log" >nul || exit /b 1
type "%prefix%.log"
