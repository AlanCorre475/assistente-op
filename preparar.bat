@echo off
rem Prepara o Assistente de OP no PC de casa: instala o que falta,
rem baixa o modelo e mede quantas perguntas ele acerta.
chcp 65001 >nul
set PYTHONIOENCODING=utf-8
cd /d "%~dp0"

echo [1 de 4] Procurando o Python...
where py >nul 2>nul
if errorlevel 1 (
    choice /c SN /m "O Python nao esta instalado. Instalar agora"
    if errorlevel 2 goto parou
    winget install -e --id Python.Python.3.13
    goto reabrir
)

echo [2 de 4] Procurando o Ollama...
where ollama >nul 2>nul
if errorlevel 1 (
    choice /c SN /m "O Ollama nao esta instalado. Instalar agora"
    if errorlevel 2 goto parou
    winget install -e --id Ollama.Ollama
    goto reabrir
)

echo [3 de 4] Baixando o modelo (cerca de 1 GB na primeira vez)...
call ollama pull qwen2.5:1.5b
if errorlevel 1 goto erro
py -m pip install -q -r requirements.txt
if errorlevel 1 goto erro

echo [4 de 4] Fazendo 33 perguntas. Pode demorar alguns minutos. Nao feche esta janela...
py -u avaliar.py > resultado.txt
if errorlevel 1 goto erro
type resultado.txt
echo.
echo Pronto! O resultado ficou no arquivo resultado.txt
echo Para usar o programa, abra o iniciar.bat
pause
exit /b 0

:reabrir
echo.
echo Se a instalacao deu certo, feche esta janela e abra o preparar.bat de novo.
pause
exit /b 0

:parou
echo Nada foi instalado.
pause
exit /b 1

:erro
echo.
echo Algo deu errado. Tire um print desta janela.
pause
exit /b 1