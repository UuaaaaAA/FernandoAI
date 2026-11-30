@echo off
setlocal EnableExtensions
cd /d "%~dp0"

echo =======================================
echo     Fernando AI - Preparacao Windows
echo =======================================
echo.
echo Este assistente pede autorizacao antes de instalar dependencias ou descarregar modelos.
echo.

py -3 -c "import sys; sys.exit(0 if sys.version_info >= (3,10) else 1)" >nul 2>nul
if errorlevel 1 goto python_missing
echo [OK] Python 3.10+ encontrado.

echo.
choice /C SN /N /M "Instalar a dependencia Pillow com pip (requer internet)? [S/N] "
if errorlevel 2 goto skip_pillow
py -3 -m pip install -r requirements.txt
if errorlevel 1 goto pillow_error
echo [OK] Dependencias Python instaladas.
:skip_pillow

echo.
where ollama >nul 2>nul
if errorlevel 1 goto ollama_missing
echo [OK] Ollama encontrado no PATH.

echo.
echo Os modelos de IA podem ocupar varios GB de espaco em disco.
choice /C SN /N /M "Descarregar qwen2.5:3b e qwen3-vl:2b com Ollama? [S/N] "
if errorlevel 2 goto done
ollama pull qwen2.5:3b
if errorlevel 1 goto model_error
ollama pull qwen3-vl:2b
if errorlevel 1 goto model_error
echo [OK] Modelos descarregados.

:done
echo.
echo Preparacao terminada. Inicia o Ollama e executa INICIAR_WINDOWS.bat.
pause
exit /b 0

:python_missing
echo [ERRO] Python 3.10+ nao encontrado pelo comando "py -3".
echo Instala Python a partir de https://www.python.org/downloads/windows/
echo Inclui o Python Launcher na instalacao e volta a executar este ficheiro.
pause
exit /b 1

:pillow_error
echo [ERRO] Falha ao instalar Pillow. Verifica a ligacao a internet e o pip.
pause
exit /b 1

:ollama_missing
echo [AVISO] Ollama nao foi encontrado no PATH.
echo Instala o Ollama em https://ollama.com/download/windows
echo A dependencia Pillow ja pode ter sido instalada com sucesso.
pause
exit /b 1

:model_error
echo [ERRO] Falha ao descarregar um dos modelos Ollama.
echo Verifica a ligacao, espaco livre e se o Ollama esta a funcionar.
pause
exit /b 1
