@echo off
title PhoneSpeed - Setup & Dependency Installer
cd /d "%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0tools\setup_deps.ps1"
echo.
pause
