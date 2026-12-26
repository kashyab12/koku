@echo off
setlocal
set "BENCH_WPF="
if "%3"=="wpf" set "BENCH_WPF=1"
call .\session.cmd %1 %2 %3 || exit /b 1
call .\exercise.cmd %1 %2 %3 || exit /b 1
