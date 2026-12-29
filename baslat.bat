@echo off
chcp 65001 >nul
title Raf
cd /d "%~dp0"
if not exist motor\llama-server.exe (
  echo Motor aciliyor...
  powershell -NoProfile -Command "Expand-Archive -Force raf-motor-win-x64.zip ."
)
if not exist ayarlar.json (
  copy ayarlar.ornek.json ayarlar.json >nul
  echo Ilk kurulum: acilan dosyada "model" satirina dizilmis modelin yolunu yaz, kaydet, kapat.
  notepad ayarlar.json
)
py -3 raf.py
pause
