@echo off
title Cosmetic Matrix Core Reroll
cd /d "%~dp0"
where py >nul 2>nul
if %errorlevel%==0 (
    py -3 matrix_core_reroll.py --kind cosmetic %*
) else (
    python matrix_core_reroll.py --kind cosmetic %*
)
echo.
pause
