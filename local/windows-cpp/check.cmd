@echo off
setlocal
set "BENCH_WORKER="
if "%1"=="1" (
  call .\session.cmd legacy 1 standard || exit /b 1
  call .\session.cmd modern 1 standard || exit /b 1
  call .\session.cmd modern 1 popup || exit /b 1
  call .\session.cmd legacy 1 popup || exit /b 1
) else if "%1"=="2" (
  call .\session.cmd legacy 2 popup || exit /b 1
  call .\session.cmd modern 2 popup || exit /b 1
  call .\session.cmd modern 2 standard || exit /b 1
  call .\session.cmd legacy 2 standard || exit /b 1
) else (
  exit /b 1
)
set "BENCH_WORKER=1"
for %%s in (standard popup) do for %%v in (legacy modern) do call :exercise %%v %1 %%s || exit /b 1
exit /b 0

:exercise
set "VARIANT=%1"
set "BENCH_POPUP="
if "%3"=="popup" set "BENCH_POPUP=1"
if exist "%1-%2-%3-worker.log" exit /b 1
"%1\bench.exe" || exit /b 1
move result.log "%1-%2-%3-worker.log" >nul || exit /b 1
exit /b 0
