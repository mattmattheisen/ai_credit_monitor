@echo off
REM AI Credit Cycle Monitor launcher. Double-click to run.
REM First run sets everything up (a few minutes). Later runs start in seconds.
title AI Credit Cycle Monitor
cd /d "%~dp0"

REM --- Find Python ---------------------------------------------------------
set "PY="
where py >nul 2>nul
if %errorlevel%==0 set "PY=py"
if defined PY goto have_python
where python >nul 2>nul
if %errorlevel%==0 set "PY=python"
if defined PY goto have_python
echo.
echo Python is not installed. Install it from https://www.python.org/downloads/
echo During install, tick the box "Add Python to PATH". Then double-click this file again.
echo.
pause
exit /b 1

:have_python
REM --- One-time setup ------------------------------------------------------
if exist ".venv\Scripts\python.exe" goto have_venv
echo.
echo First run: installing what the dashboard needs. This takes a few minutes...
echo.
%PY% -m venv .venv
if errorlevel 1 goto fail
".venv\Scripts\python.exe" -m pip install --upgrade pip
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto fail

:have_venv
REM --- SEC contact (asked once, saved to sec_user_agent.txt) --------------
if exist "sec_user_agent.txt" goto have_agent
echo.
echo The SEC requires a name and email to download company filings.
set /p "SECNAME=Your name: "
set /p "SECEMAIL=Your email: "
> "sec_user_agent.txt" echo %SECNAME% %SECEMAIL%

:have_agent
set /p SEC_USER_AGENT=<"sec_user_agent.txt"

REM --- Skip Streamlit's first-run email prompt ---------------------------
if not exist "%USERPROFILE%\.streamlit" mkdir "%USERPROFILE%\.streamlit"
if not exist "%USERPROFILE%\.streamlit\credentials.toml" (
  > "%USERPROFILE%\.streamlit\credentials.toml" echo [general]
  >> "%USERPROFILE%\.streamlit\credentials.toml" echo email = ""
)

REM --- Run -----------------------------------------------------------------
echo.
echo Starting the dashboard. Your browser will open shortly.
echo Keep this window open while you use it. Close it to stop the dashboard.
echo.
".venv\Scripts\python.exe" -m streamlit run app.py --browser.gatherUsageStats false
pause
exit /b 0

:fail
echo.
echo Setup failed. Copy the messages above and paste them into the chat with Claude.
echo.
pause
exit /b 1
