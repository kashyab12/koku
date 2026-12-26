@echo off
setlocal
set "BENCH_WORKER=1"
set "BENCH_POPUP="
set "BENCH_WPF="
if "%1"=="wpf" set "BENCH_WPF=1"
set "VARIANT=batch"
if exist detail-%1.log exit /b 1
if exist stderr.log move /y stderr.log previous.log >nul
"batch\bench.exe" || exit /b 1
move result.log detail-%1.log >nul || exit /b 1
move stderr.log detail-phases-%1.log >nul || exit /b 1
type detail-%1.log
