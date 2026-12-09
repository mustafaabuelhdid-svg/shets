@echo off
cd /d "%~dp0"
py -m pip install -r requirements-web.txt
py -m streamlit run web_app.py
pause
