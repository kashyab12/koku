@echo off
setlocal
set "PROFILE=1"
set "BENCH_WORKER=1"
set "BENCH_POPUP="
set "BENCH_WPF="
if "%2"=="popup" set "BENCH_POPUP=1"
if "%2"=="wpf" set "BENCH_WPF=1"
set "VARIANT=%1"
if exist detail-%1-%2.log exit /b 1
if exist stderr.log move /y stderr.log previous.log >nul
"%1\bench.exe" || exit /b 1
move result.log detail-%1-%2.log >nul || exit /b 1
move stderr.log phases-%1-%2.log >nul || exit /b 1
type detail-%1-%2.log
