@echo off
setlocal

set "PYTHON_EXE=D:\a3\envs\ENVS\myenv\python.exe"
if not exist "%PYTHON_EXE%" (
    echo Python 3.12 interpreter was not found at %PYTHON_EXE%
    exit /b 1
)

cd /d "%~dp0"
"%PYTHON_EXE%" backend\run.py
