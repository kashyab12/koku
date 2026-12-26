@echo off
setlocal
set "BENCH_POPUP="
set "BENCH_WORKER="
set "VARIANT=race"
copy bench.exe race\bench.exe >nul || exit /b 1
copy run.mjs main.mjs >nul || exit /b 1
copy /y race.mjs run.mjs >nul || exit /b 1
for %%i in (1 2 3) do call :run %%i || exit /b 1
move /y main.mjs run.mjs >nul || exit /b 1
exit /b 0

:run
set "RACE=%1"
if exist race-%1.log exit /b 1
race\bench.exe || exit /b 1
move result.log race-%1.log >nul || exit /b 1
type race-%1.log
