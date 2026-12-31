@echo off
REM gerar_exe.bat - WebCal_Virtual_PC_Santa_Fontes 2026.12.31.17.24
REM Gera o exe com PyInstaller a partir do WebCal_Virtual_PC_Santa_Fontes.spec.
REM Rode este arquivo na pasta do programa, no Windows.
REM Nao apaga dist\build antes dos testes passarem.
setlocal EnableDelayedExpansion

echo [1/10] Conferindo o Python...
python --version >nul 2>&1
if errorlevel 1 (
  echo ERRO: Python nao encontrado. Instale o Python 3.11 ou 3.12 e marque "Add python.exe to PATH".
  pause
  exit /b 1
)
python --version

echo [2/10] Conferindo o PyInstaller...
python -m PyInstaller --version >nul 2>&1
if errorlevel 1 (
  echo PyInstaller nao encontrado. Instalando...
  python -m pip install pyinstaller
  if errorlevel 1 (
    echo ERRO: nao consegui instalar o PyInstaller.
    pause
    exit /b 1
  )
)
python -m PyInstaller --version

echo [3/10] Instalando as bibliotecas do requirements.txt...
python -m pip install -r requirements.txt
if errorlevel 1 (
  echo ERRO: falhou a instalacao do requirements.txt.
  pause
  exit /b 1
)

echo [4/10] Conferindo os modulos ANTES de apagar qualquer coisa...
python -c "import cv2, numpy, PIL, pyvirtualcam; print('cv2 OK'); print('numpy OK'); print('PIL OK'); print('pyvirtualcam OK')"
if errorlevel 1 (
  echo ERRO: falta um modulo. Veja a mensagem acima e instale de novo.
  pause
  exit /b 1
)

echo [5/10] Rodando os testes (pytest). Se falhar, o build PARA aqui...
python -m pytest -v
if errorlevel 1 (
  echo ERRO: um teste falhou. Corrija antes de gerar o exe.
  pause
  exit /b 1
)
echo Testes OK.

echo [6/10] Apagando a pasta dist e build antigas...
if exist dist rmdir /s /q dist
if exist build rmdir /s /q build

echo [7/10] Compilando com o PyInstaller (WebCal_Virtual_PC_Santa_Fontes.spec)...
python -m PyInstaller WebCal_Virtual_PC_Santa_Fontes.spec
if errorlevel 1 (
  echo ERRO: o PyInstaller falhou.
  pause
  exit /b 1
)

echo [8/10] Conferindo o exe...
if not exist "dist\WebCal_Virtual_PC_Santa_Fontes\WebCal_Virtual_PC_Santa_Fontes.exe" (
  echo ERRO: o exe nao foi criado em dist\WebCal_Virtual_PC_Santa_Fontes\WebCal_Virtual_PC_Santa_Fontes.exe
  pause
  exit /b 1
)
for %%A in ("dist\WebCal_Virtual_PC_Santa_Fontes\WebCal_Virtual_PC_Santa_Fontes.exe") do set TAM=%%~zA
echo Tamanho do exe: !TAM! bytes
if !TAM! LSS 10000000 (
  echo ERRO: o exe ficou pequeno demais ^(!TAM! bytes^). Provavel falta de biblioteca no pacote.
  pause
  exit /b 1
)
echo Exe OK, com dezenas de MB.

echo [9/10] Testando o exe com --testar-modulos...
"dist\WebCal_Virtual_PC_Santa_Fontes\WebCal_Virtual_PC_Santa_Fontes.exe" --testar-modulos
if errorlevel 1 (
  echo ERRO: o exe falhou no teste de modulos. Veja a mensagem acima.
  pause
  exit /b 1
)
echo Teste do executavel OK.

echo [10/10] Pronto.
echo O exe ficou em: dist\WebCal_Virtual_PC_Santa_Fontes\WebCal_Virtual_PC_Santa_Fontes.exe
echo Para instalar com atalho, compile o WebCal_Virtual_PC_Santa_Fontes.iss no Inno Setup 6.
echo Lembre: para a webcam virtual funcionar, instale o OBS Studio, abra o OBS uma vez e ligue a Camera Virtual.
pause
exit /b 0
