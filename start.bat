@echo off
setlocal
python "%~dp0afk_discord.py"
set "exit_code=%errorlevel%"
if not "%exit_code%"=="0" pause
exit /b %exit_code%
