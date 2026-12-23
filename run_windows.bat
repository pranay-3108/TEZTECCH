@echo off
setlocal
cd /d "%~dp0"
echo.
echo ================================================
echo        TEZTECH VIDEO STUDIO V5 - STARTUP
echo ================================================
echo.
where ffmpeg >nul 2>nul
if errorlevel 1 (
  echo ERROR: FFmpeg was not found in PATH.
  echo Install FFmpeg, add its bin folder to PATH, then reopen this file.
  echo The app needs both ffmpeg.exe and ffprobe.exe.
  echo.
  pause
  exit /b 1
)
where ffprobe >nul 2>nul
if errorlevel 1 (
  echo ERROR: FFprobe was not found in PATH. It is usually installed with FFmpeg.
  echo Add the folder containing ffprobe.exe to PATH, then reopen this file.
  echo.
  pause
  exit /b 1
)
netstat -ano | findstr ":8000" | findstr "LISTENING" >nul
if not errorlevel 1 (
  echo ERROR: Port 8000 is already in use.
  echo Close the Command Prompt window for any older Teztech Video Studio version,
  echo then run this V5 launcher again. This prevents the browser opening an old build.
  echo.
  pause
  exit /b 1
)
if not exist ".venv\Scripts\python.exe" (
  echo Creating the Python virtual environment...
  py -3 -m venv .venv
  if errorlevel 1 goto :error
)
call ".venv\Scripts\activate.bat"
python -m pip install --upgrade pip
if errorlevel 1 goto :error
pip install -r requirements.txt
if errorlevel 1 goto :error
echo.
echo Opening Teztech Video Studio V5 at http://127.0.0.1:8000
start "" /b cmd /c "timeout /t 2 >nul & start http://127.0.0.1:8000"
echo Keep this window open while you use the platform.
python -m uvicorn app:app --host 127.0.0.1 --port 8000
if errorlevel 1 goto :error
goto :eof
:error
echo.
echo Startup failed. Read the error above, then try again.
pause
