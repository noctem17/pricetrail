@echo off
rem Captura los precios una vez. Pensado para el Programador de tareas de Windows.
cd /d "%~dp0.."
".venv\Scripts\python.exe" main.py collect >> "data\collect.log" 2>&1
