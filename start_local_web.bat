@echo off
set ROOT=%~dp0
powershell -ExecutionPolicy Bypass -File "%ROOT%start_local_web.ps1"
