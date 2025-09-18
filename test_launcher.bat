@echo off
chcp 65001 >nul 2>&1
title Test Launcher
echo Тест запуска лаунчера успешен!
echo.
echo Нажмите любую клавишу чтобы закрыть окно...
pause >nul
del "%~f0" 2>nul
