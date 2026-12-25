@echo off
setlocal DisableDelayedExpansion
set "PYTHONUTF8=1"
if not exist "%~dp0.venv\Scripts\python.exe" (
  echo Run setup.bat --stage app first. 1>&2
  exit /b 1
)
pushd "%~dp0" || exit /b 1
".venv\Scripts\python.exe" -B -m studio.main %*
set "STUDIO_EXIT=%errorlevel%"
popd
exit /b %STUDIO_EXIT%
