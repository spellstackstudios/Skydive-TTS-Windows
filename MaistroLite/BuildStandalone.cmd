@echo off
setlocal
cd /d "%~dp0"
call BuildVoice.cmd || exit /b 1
set "options=--noconfirm --onefile --log-level WARN --add-binary Voice.exe:. --add-data ../NOTICES.txt:."
python -m PyInstaller %options% --windowed --name Maistro-Lite server.py || exit /b 1
python -m PyInstaller %options% --console --name Maistro-Lite-CLI server.py || exit /b 1
copy /Y ..\NOTICES.txt dist\NOTICES.txt
