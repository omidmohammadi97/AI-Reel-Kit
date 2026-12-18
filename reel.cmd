@echo off
setlocal
cd /d "%~dp0"
if /I "%~1"=="post" goto post
if /I "%~1"=="cover" goto cover
if not exist ".editor\runtime\env\Scripts\python.exe" (
  echo Run setup.ps1 first.
  exit /b 1
)
".editor\runtime\env\Scripts\python.exe" -X utf8 ".editor\engine\reel.py" %*
exit /b %errorlevel%
:post
if exist ".editor\runtime\env\Scripts\python.exe" (
  ".editor\runtime\env\Scripts\python.exe" -X utf8 ".editor\engine\post.py" %2 %3 %4 %5
) else (
  echo Use Codex to draft captions from a transcript, or run setup.ps1 first.
  exit /b 1
)
exit /b %errorlevel%
:cover
if not exist ".editor\runtime\env\Scripts\python.exe" (
  echo Run setup.ps1 first.
  exit /b 1
)
".editor\runtime\env\Scripts\python.exe" -X utf8 ".editor\engine\cover.py" %2 %3 %4 %5 %6 %7 %8 %9
exit /b %errorlevel%
