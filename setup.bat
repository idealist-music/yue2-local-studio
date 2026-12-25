@echo off
setlocal DisableDelayedExpansion
set "PYTHONUTF8=1"
if defined STUDIO_SETUP_PYTHON goto custom
where py >nul 2>nul
if errorlevel 1 goto pathpython
py -0p 2>nul | findstr /r /c:"-3\.11 " /c:"-V:3\.11 " /c:"-V:3\.11\[-64\]" >nul
if not errorlevel 1 goto py311
:pathpython
python -c "import sys; raise SystemExit(0 if sys.platform == 'win32' and (3,10) <= sys.version_info[:2] <= (3,12) and sys.maxsize > 2**32 else 1)" >nul 2>nul
if errorlevel 1 goto missing
python -B "%~dp0setup_assistant.py" %*
exit /b %errorlevel%
:py311
py -3.11 -B "%~dp0setup_assistant.py" %*
exit /b %errorlevel%
:custom
"%STUDIO_SETUP_PYTHON%" -B "%~dp0setup_assistant.py" %*
exit /b %errorlevel%
:missing
echo Install 64-bit Python 3.11, or set STUDIO_SETUP_PYTHON to a full Python 3.10-3.12 executable path. 1>&2
exit /b 1
