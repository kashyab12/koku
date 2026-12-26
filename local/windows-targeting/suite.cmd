@echo off
setlocal
call .\measure.cmd verify || exit /b 1
for %%i in (fixed snapshot base) do call .\session.cmd %%i 1 popup || exit /b 1
for %%i in (base fixed snapshot) do call .\session.cmd %%i 1 standard || exit /b 1
for %%i in (snapshot base fixed) do call .\session.cmd %%i 2 standard || exit /b 1
for %%i in (base snapshot fixed) do call .\session.cmd %%i 2 popup || exit /b 1
for %%i in (fixed snapshot base) do call .\session.cmd %%i 3 standard || exit /b 1
for %%i in (snapshot fixed base) do call .\session.cmd %%i 3 popup || exit /b 1
