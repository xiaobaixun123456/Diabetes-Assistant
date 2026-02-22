@echo off
REM 语音服务启动脚本
REM 安装依赖：pip install -r requirements.txt

set "PYTHON_SCRIPT=voice_service_api.py"
set "PORT=5000"

echo ========================================
echo 语音服务启动脚本
echo ========================================
echo 1. 检查Python环境...

python --version >nul 2>&1
if errorlevel 1 (
    echo 错误: 未安装Python或Python不在PATH中
    echo 请先安装Python 3.8+并添加到环境变量
    pause
    exit /b 1
)

echo 2. 检查依赖...
pip list | findstr "flask flask-cors pygame edge_tts langchain-ollama langchain-core pyaudio requests vosk" >nul 2>&1
if errorlevel 1 (
    echo 3. 安装依赖...
    pip install -r requirements.txt
    if errorlevel 1 (
        echo 错误: 依赖安装失败
        pause
        exit /b 1
    )
)

echo 3. 启动语音服务API...
echo 服务将运行在：http://localhost:%PORT%
echo 按 Ctrl+C 停止服务

echo.
python "%PYTHON_SCRIPT%"

if errorlevel 1 (
    echo.
    echo 错误: 服务启动失败
    pause
    exit /b 1
)
