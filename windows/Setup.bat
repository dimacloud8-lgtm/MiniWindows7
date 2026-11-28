@echo off
chcp 65001 >nul
title MiniWin 7 Setup
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0MiniWin7-Setup.ps1"
