@echo off
setlocal
rem From driver root in an x64 VS developer prompt. Use a fresh output directory.
if "%~1"=="" exit /b 2
set "out=%~f1"
set "src=%CD%"
mkdir "%out%" || exit /b 2
pushd "%out%" || exit /b 2
set "cc=%ProgramFiles%\LLVM\bin\clang-cl.exe"
set "MD_ADAPTER=%CD%\fake.dll"
"%cc%" /nologo /O2 /std:c11 /LD "%src%\engine\fake.c" /Fefake.dll /link /export:md_open /export:md_close /export:md_cancel /export:md_wait /export:md_probe /export:md_tree /export:md_frame /export:md_send || goto fail
"%cc%" /nologo /O2 /std:c11 /c "%src%\engine\bridge.c" || goto fail
"%cc%" /nologo /O2 /EHsc /std:c++20 "%src%\engine\worker.cpp" bridge.obj /Feworker.exe || goto fail
cl /nologo /O2 /W4 /WX /EHsc /std:c++20 /I"%src%\client" "%src%\local\tests\windows-pipes\tests.cpp" ole32.lib /Fetests.exe || goto fail
.\tests.exe || goto fail
popd
exit /b 0
:fail
popd
exit /b 1
