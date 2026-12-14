@echo off
setlocal
chcp 65001 >nul
"%~dp0runtime\python.exe" -B -X utf8 -u "%~dp0app\enable_heic.py"
set "rc=%errorlevel%"
if not defined PPT_SCAN_QUIET pause
exit /b %rc%
