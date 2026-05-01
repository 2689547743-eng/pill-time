@echo off
set ROOT=%~dp0
powershell -ExecutionPolicy Bypass -File "%ROOT%stop_local_web.ps1"
