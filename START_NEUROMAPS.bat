@echo off
cd /d "%~dp0"
title NeuroMaps India
where py >nul 2>nul
if %errorlevel%==0 (
  py -3 server.py
) else (
  python server.py
)
if errorlevel 1 (
  echo Install Python 3 from python.org, then run this file again.
  pause
)
