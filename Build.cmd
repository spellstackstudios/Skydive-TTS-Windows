@echo off
setlocal
cd /d "%~dp0"
for %%i in (App Plugin) do (
 set "name=%%i"
 if "%%i"=="App" (
 python -m PyInstaller --clean --noconfirm --onefile --windowed --name Skydive-TTS --add-data "voice.ps1:." skydive_tts.py || exit /b 1
 ) else (
 python -m PyInstaller --clean --noconfirm --onefile --console --name Skydive-TTS-Plugin --add-data "voice.ps1:." skydive_tts.py || exit /b 1
 )
)
python package.py
