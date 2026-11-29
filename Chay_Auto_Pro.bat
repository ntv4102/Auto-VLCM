@echo off
chcp 65001 >nul
title Auto VLCM - Mong Chi Ton Pro Edition
echo ========================================================
echo  KHOI DONG AUTO VLCM / MONG CHI TON - CHAY NGAM (PRO)
echo ========================================================
cd /d "%~dp0"
python auto_vlcm_master.py
pause
