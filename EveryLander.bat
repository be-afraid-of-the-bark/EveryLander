@echo off
rem Double-click this to open EveryLander.
if not exist "%~dp0code\app.pyw" (
  echo Unzip the whole EveryLander folder first, then open this again.
  pause
  exit /b 1
)
for %%p in (pythonw.exe pyw.exe) do (
  where /q %%p && (
    start "" /d "%~dp0code" %%p "%~dp0EveryLander.pyw"
    exit /b 0
  )
)
echo EveryLander needs Python. Get it from https://python.org and tick "Add python.exe to PATH".
pause
exit /b 1
