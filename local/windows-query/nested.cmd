@echo off
setlocal
set "fx=%WINDIR%\Microsoft.NET\Framework64\v4.0.30319"
"%fx%\csc.exe" /nologo /out:Nested.exe /r:"%fx%\WPF\WindowsBase.dll" /r:"%fx%\WPF\PresentationCore.dll" /r:"%fx%\WPF\PresentationFramework.dll" /r:"%fx%\System.Xaml.dll" /r:"%fx%\WPF\UIAutomationProvider.dll" /r:"%fx%\WPF\UIAutomationTypes.dll" Nested.cs || exit /b 1
set "BENCH_WORKER="
copy run.mjs backup.mjs >nul || exit /b 1
copy /y nested.mjs run.mjs >nul || exit /b 1
for %%v in (batch plan) do for %%i in (duplicate modal self) do call :run %%v %%i || goto failed
move /y backup.mjs run.mjs >nul || exit /b 1
exit /b 0
:failed
move /y backup.mjs run.mjs >nul
exit /b 1
:run
set "VARIANT=%1"
set "NESTED=%2"
if exist nested-%1-%2.log exit /b 1
%1\bench.exe || exit /b 1
move result.log nested-%1-%2.log >nul || exit /b 1
type nested-%1-%2.log
