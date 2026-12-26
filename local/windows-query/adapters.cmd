@echo off
setlocal
set "BENCH_WPF=1"
for %%v in (plan batch legacy focus subtree) do call .\session.cmd %%v 2 wpf || exit /b 1
