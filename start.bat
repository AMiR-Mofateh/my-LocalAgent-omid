@echo off
title Omid
cd /d "%~dp0"
if not exist venv\Scripts\python.exe (
    echo First run detected - installing Omid...
    call setup.bat
)
call venv\Scripts\activate.bat
python -m local_agent serve %*
