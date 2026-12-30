@echo off
cd /d "%~dp0"
echo Editing every new clip in the footage folder. Keep this window open.
if exist .venv\Scripts\python.exe (.venv\Scripts\python.exe reel.py) else (python reel.py)
pause
