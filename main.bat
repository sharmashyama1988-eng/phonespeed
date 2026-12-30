@echo off
chcp 65001 >nul
title PhoneSpeed - Android Extreme Optimization Console
cd /d "%~dp0"

where python >nul 2>nul
if %ERRORLEVEL%==0 (
    set "PY=python"
) else (
    where py >nul 2>nul
    if %ERRORLEVEL%==0 (
        set "PY=py -3"
    ) else (
        echo [ERROR] Python 3 not found in PATH!
        echo Install Python 3 from https://www.python.org/downloads/ and check "Add Python to PATH".
        pause
        exit /b 1
    )
)

%PY% "%~dp0phonespeed.py" %*
set "RC=%ERRORLEVEL%"
if not "%RC%"=="0" (
    echo.
    echo [EXIT CODE %RC%] Press any key to close...
    pause >nul
)
