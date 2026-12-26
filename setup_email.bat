@echo off
cd /d "%~dp0"
title ArchiCraft email setup
echo This turns on the emails of the site on THIS computer.
echo.
python scripts\setup_email.py
echo.
pause
