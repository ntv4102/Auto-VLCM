@echo off
title Auto VLCM - Mong Kiem Hiep (Click Ngam)
:: Kiem tra quyen Administrator
net session >nul 2>&1
if %errorLevel% == 0 (
    goto :gotAdmin
) else (
    echo [THONG BAO] Dang yeu cau quyen Administrator de tuong tac voi Game...
    powershell -Command "Start-Process cmd -ArgumentList '/c \"\"%~f0\"\"' -Verb RunAs"
    exit /b
)

:gotAdmin
cd /d "%~dp0"
python auto_vlcm_background.py
