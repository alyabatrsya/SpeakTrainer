@echo off
cd /d "%~dp0"
echo Starting SpeakTrainer...
start "" http://127.0.0.1:8051
".venv\Scripts\python.exe" app.py
pause
