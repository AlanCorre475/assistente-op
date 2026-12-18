@echo off
rem Abre o Assistente de OP (so neste computador)
rem Endereco: http://localhost:8520
cd /d "%~dp0"
py -m streamlit run app.py --server.address localhost --server.port 8520
pause
