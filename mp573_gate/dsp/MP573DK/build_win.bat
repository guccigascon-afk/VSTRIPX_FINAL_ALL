@echo off
setlocal
set "CMAKE_EXE="
where cmake >nul 2>nul && for /f "delims=" %%i in ('where cmake') do set "CMAKE_EXE=%%i"
if not defined CMAKE_EXE (
  for /f "delims=" %%i in ('dir /b /s "C:\Program Files\Microsoft Visual Studio\cmake.exe" 2^>nul') do if not defined CMAKE_EXE set "CMAKE_EXE=%%i"
)
if not defined CMAKE_EXE (
  echo Khong tim thay cmake.exe
  exit /b 1
)
"%CMAKE_EXE%" -B build -DCMAKE_BUILD_TYPE=Release
if errorlevel 1 exit /b 1
"%CMAKE_EXE%" --build build --config Release --target MP573DK_VST3
if errorlevel 1 exit /b 1
echo.
echo XONG! File VST3 tai: build\MP573DK_artefacts\Release\VST3\MP573 DK.vst3
pause
