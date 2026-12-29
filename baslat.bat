@echo off
chcp 65001 >nul
title Raf
cd /d "%~dp0"
if not exist ayarlar.json (
  copy ayarlar.ornek.json ayarlar.json >nul
  echo Ilk kurulum: acilan dosyada model ve llama yollarini kendi bilgisayarina gore yaz, kaydet, kapat.
  notepad ayarlar.json
)
py -3 raf.py
pause
