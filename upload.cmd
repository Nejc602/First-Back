@echo off
rem Puts this folder on GitHub. What it does is written in installer\upload.py.
cd /d "%~dp0"
where /q py
if errorlevel 1 (python installer\upload.py) else (py installer\upload.py)
pause
