@echo off
setlocal
set "BENCH_WORKER=1"
set "BENCH_POPUP="
set "BENCH_WPF="
if "%3"=="popup" set "BENCH_POPUP=1"
if "%3"=="wpf" set "BENCH_WPF=1"
set "VARIANT=%1"
if exist "%1-%2-%3-worker.log" exit /b 1
"%1\bench.exe" || exit /b 1
move result.log "%1-%2-%3-worker.log" >nul || exit /b 1
type "%1-%2-%3-worker.log"
