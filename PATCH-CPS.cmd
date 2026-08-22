@echo off
title CS-F5330D Forced Narrow CPS Patcher
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0_internal\Patch-CSF5330D.ps1"
echo.
pause
