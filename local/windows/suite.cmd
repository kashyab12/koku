@echo off
setlocal
call .\measure.cmd verify || exit /b 1
if exist 1.csv exit /b 1
set "BENCH_POPUP="
for %%i in (1 2 3) do call :session %%i || exit /b 1
set "BENCH_POPUP=1"
call :session 4 || exit /b 1
node.exe check.mjs || exit /b 1
exit /b 0

:session
set "BENCH_LOCAL=%1"
.\bench.exe || exit /b 1
move samples.csv %1.csv >nul || exit /b 1
exit /b 0
