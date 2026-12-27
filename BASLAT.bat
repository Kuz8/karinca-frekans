@echo off
chcp 65001 >nul
REM Karinca-Frekans TUBITAK Projesi - Cift Tikla Baslatici
REM Destek ve Kaynak Beyani: Yapay zeka asistani (Google Antigravity / Gemini) destegiyle gelistirilmistir.
cd /d "%~dp0"
".venv\Scripts\python.exe" run.py
pause
