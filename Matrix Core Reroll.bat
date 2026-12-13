@echo off
cd /d "%~dp0"
where pyw >nul 2>nul
if %errorlevel%==0 (
    start "" pyw -3 reroll_gui.py %*
) else (
    start "" pythonw reroll_gui.py %*
)
