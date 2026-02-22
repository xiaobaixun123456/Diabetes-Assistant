import sys
import asyncio
import wave
import json
import io
from typing import Optional, Any, Dict, List

# 原有依赖
import pygame
import edge_tts
from langchain_ollama import ChatOllama
from langchain_core.messages import HumanMessage, AIMessage
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_core.runnables.history import RunnableWithMessageHistory
from langchain_core.chat_history import InMemoryChatMessageHistory
# 导入Runnable相关基类和Pydantic字段类型
from langchain_core.runnables import RunnableSerializable
from pydantic import BaseModel, Field

# 新增语音识别依赖
import pyaudio
import requests
from vosk import Model, KaldiRecognizer, SetLogLevel

# 新增Flask依赖
from flask import Flask, request, jsonify, send_file, Response
from flask_cors import CORS

app = Flask(__name__)
CORS(app)  # 启用CORS，允许跨域请求

# --- 配置项（修正核心：合法模型名称+有效API Key）---
VOSK_MODEL_PATH = "F:\糖尿病小助手\src\main\resources\static\vosk-model-cn-0.22"  # 替换为你的vosk模型路径
AUDIO_PARAMS = {
    "format": pyaudio.paInt16,
    "channels": 1,
    "rate": 16000,
    "frames_per_buffer": 4096,
    "input": True
}

LLM_TYPE = "siliconflow"  # 可选：ollama / siliconflow
TEMPERATURE = 0.7

# Ollama配置
OLLAMA_MODEL = "qwen3:0.6b"

# 硅基流动API配置（修正：合法格式+有效API Key）
SILICONFLOW_API_KEY = "sk-orexnamrtolrudoxdbnsjljeqanvpkwpkcstyevejtugrapf"  # 【必填】替换为真实可用的API Key
SILICONFLOW_MODEL = "deepseek-ai/DeepSeek-V3.2"  # 【修正】符合API格式要求

# --- 1. 封装LLM调用函数（适配硅基流动API规范）---
def get_ollama_llm():
    """获取本地Ollama LLM实例"""
    return ChatOllama(model=OLLAMA_MODEL, temperature=TEMPERATURE)

def get_siliconflow_llm():
    """封装硅基流动API的LLM调用，适配LangChain Runnable接口"""
    class SiliconFlowLLM(RunnableSerializable):
        """继承LangChain RunnableSerializable，符合Pydantic规范"""
        api_key: str = Field(description="硅基流动API密钥")
        model: str = Field(description="硅基流动模型名称")
        temperature: float = Field(description="生成温度，控制随机性")
        base_url: str = Field(default="https://api.siliconflow.cn/v1/chat/completions", description="API请求基础地址")

        def invoke(self, input_messages: List[Any], config: Optional[Dict] = None) -> AIMessage:
            """
            实现Runnable必备的invoke方法，严格适配硅基流动API格式
            """
            # 转换消息格式（过滤无效消息，保留合法角色）
            messages = []
            for msg in input_messages:
                content = ""
                role = ""
                if isinstance(msg, HumanMessage):
                    role = "user"
                    content = msg.content.strip()
                elif isinstance(msg, AIMessage):
                    role = "assistant"
                    content = msg.content.strip()
                elif hasattr(msg, "type") and msg.type == "system" and hasattr(msg, "content"):
                    role = "system"
                    content = msg.content.strip()
                else:
                    continue
                
                # 跳过空内容消息，避免API报错
                if content:
                    messages.append({"role": role, "content": content})
            
            # 兜底：消息列表为空时添加默认消息
            if not messages:
                messages.append({"role": "user", "content": "请用简洁的中文介绍你自己"})
            
            # 构造合规的请求参数
            payload = {
                "model": self.model,
                "messages": messages,
                "temperature": self.temperature,
                "stream": False,
                "max_tokens": 2048,
                "n": 1
            }

            headers = {
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json"
            }

            try:
                response = requests.post(
                    self.base_url,
                    headers=headers,
                    data=json.dumps(payload),
                    timeout=30
                )
                # 调试：打印响应详情，便于排查错误
                if response.status_code != 200:
                    print(f"\n📌 API错误响应：{response.text}")
                response.raise_for_status()
                
                result = response.json()
                assistant_content = result["choices"][0]["message"]["content"].strip()
                return AIMessage(content=assistant_content)
            except Exception as e:
                return AIMessage(content=f"调用硅基流动API出错：{str(e)}")
        
        def _invoke(self, input: Any, config: Optional[Dict] = None) -> Any:
            """异步核心方法，复用同步invoke实现"""
            return self.invoke(input, config)
        
        @property
        def input_schema(self) -> Any:
            """输入模式，简化返回BaseModel"""
            return BaseModel
        
        @property
        def output_schema(self) -> Any:
            """输出模式，简化返回BaseModel"""
            return BaseModel

    # 实例化类（传入合规参数）
    return SiliconFlowLLM(
        api_key=SILICONFLOW_API_KEY,
        model=SILICONFLOW_MODEL,
        temperature=TEMPERATURE
    )

# --- 2. 初始化LLM和对话链 ---
if LLM_TYPE == "ollama":
    llm = get_ollama_llm()
elif LLM_TYPE == "siliconflow":
    llm = get_siliconflow_llm()
else:
    raise ValueError(f"不支持的LLM类型：{LLM_TYPE}，可选值：ollama / siliconflow")

prompt = ChatPromptTemplate.from_messages([
    ("system", "你是一个智能助手，请用简洁的中文回答问题，回答控制在100字以内。"),
    MessagesPlaceholder(variable_name="history"),
    ("human", "{input}"),
])

chain = prompt | llm

# 会话历史存储
store = {}

def get_session_history(session_id: str):
    if session_id not in store:
        store[session_id] = InMemoryChatMessageHistory()
    return store[session_id]

conversation = RunnableWithMessageHistory(
    chain,
    get_session_history,
    input_messages_key="input",
    history_messages_key="history"
)

# --- 3. pygame mixer 安全操作工具函数 ---
def safe_mixer_init():
    """安全初始化 pygame.mixer"""
    if not pygame.mixer.get_init():
        try:
            pygame.mixer.init()
            return True
        except pygame.error as e:
            print(f"\n❌ 音频模块初始化失败：{e}")
            return False
    return True

def safe_mixer_quit():
    """安全关闭 pygame.mixer"""
    if pygame.mixer.get_init():
        pygame.mixer.music.stop()
        pygame.mixer.quit()

# --- 4. 语音合成与播放 ---
async def text_to_speech(text: str, voice: str = "zh-CN-XiaoxiaoNeural") -> io.BytesIO:
    """将文本转换为语音并返回MP3数据流"""
    try:
        mp3_buffer = io.BytesIO()
        communicate = edge_tts.Communicate(text, voice)
        async for chunk in communicate.stream():
            if chunk["type"] == "audio":
                mp3_buffer.write(chunk["data"])
        mp3_buffer.seek(0)
        return mp3_buffer
    except Exception as e:
        print(f"\n❌ 语音合成失败：{e}")
        raise

# --- 5. Vosk 语音识别 ---
vosk_model = None

def init_vosk_model():
    """初始化Vosk中文模型"""
    global vosk_model
    try:
        SetLogLevel(-1)
        vosk_model = Model(VOSK_MODEL_PATH)
        print(f"\n✅ Vosk中文模型加载成功（路径：{VOSK_MODEL_PATH}）")
        return True
    except Exception as e:
        print(f"\n❌ Vosk模型加载失败：{e}")
        print("提示：1. 检查模型路径 2. 确保模型完整解压 3. 模型版本为vosk-model-cn-0.22")
        return False

def voice_to_text() -> Optional[str]:
    """录制语音并转换为文字"""
    if not vosk_model:
        return None
    
    p = pyaudio.PyAudio()
    recognizer = None
    stream = None
    
    try:
        recognizer = KaldiRecognizer(vosk_model, AUDIO_PARAMS["rate"])
        recognizer.SetWords(True)
        
        stream = p.open(**AUDIO_PARAMS)
        print("\n🎤 开始录音（请说话，停止录音请按 Ctrl+C）...")
        
        while True:
            data = stream.read(AUDIO_PARAMS["frames_per_buffer"], exception_on_overflow=False)
            if len(data) == 0:
                break
            if recognizer.AcceptWaveform(data):
                result = recognizer.Result()
                text = json.loads(result).get("text", "")
                if text.strip():
                    return text.strip()
        
        final_result = recognizer.FinalResult()
        final_text = json.loads(final_result).get("text", "")
        return final_text.strip() if final_text.strip() else None
    except KeyboardInterrupt:
        print("\n🛑 已停止录音，正在识别...")
        if recognizer:
            final_result = recognizer.FinalResult()
            final_text = json.loads(final_result).get("text", "")
            return final_text.strip() if final_text.strip() else None
    except Exception as e:
        print(f"\n❌ 语音识别失败：{e}")
        return None
    finally:
        if stream:
            stream.stop_stream()
            stream.close()
        p.terminate()

# --- API端点定义 ---

# 健康检查端点
@app.route('/health', methods=['GET'])
def health_check():
    """健康检查端点"""
    return jsonify({"status": "ok", "message": "语音服务API正常运行"})

# LLM对话端点
@app.route('/api/chat', methods=['POST'])
def chat():
    """LLM对话API端点"""
    try:
        data = request.get_json()
        user_input = data.get('input', '').strip()
        session_id = data.get('session_id', 'default_session')
        
        if not user_input:
            return jsonify({"error": "输入内容不能为空"}), 400
        
        session_config = {"configurable": {"session_id": session_id}}
        response = conversation.invoke(
            {"input": user_input},
            config=session_config
        )
        
        return jsonify({"response": response.content})
    except Exception as e:
        return jsonify({"error": f"对话处理失败：{str(e)}"}), 500

# 语音识别端点
@app.route('/api/speech-to-text', methods=['POST'])
def speech_to_text():
    """语音识别API端点"""
    try:
        if not vosk_model:
            return jsonify({"error": "Vosk模型未初始化"}), 500
        
        # 从请求中获取音频文件
        if 'audio' not in request.files:
            # 如果没有音频文件，使用麦克风录制
            text = voice_to_text()
        else:
            # 处理上传的音频文件
            audio_file = request.files['audio']
            # 读取音频文件
            wf = wave.open(audio_file, 'rb')
            
            if wf.getnchannels() != 1 or wf.getsampwidth() != 2 or wf.getframerate() != 16000:
                return jsonify({"error": "音频格式必须为单声道、16位、16000Hz"}), 400
            
            recognizer = KaldiRecognizer(vosk_model, 16000)
            recognizer.SetWords(True)
            
            while True:
                data = wf.readframes(4096)
                if len(data) == 0:
                    break
                if recognizer.AcceptWaveform(data):
                    result = recognizer.Result()
                    text = json.loads(result).get("text", "")
                    if text.strip():
                        return jsonify({"text": text})
            
            final_result = recognizer.FinalResult()
            text = json.loads(final_result).get("text", "")
        
        if not text:
            return jsonify({"error": "未识别到有效语音内容"}), 400
        
        return jsonify({"text": text})
    except Exception as e:
        return jsonify({"error": f"语音识别失败：{str(e)}"}), 500

# 语音合成端点
@app.route('/api/text-to-speech', methods=['POST'])
def text_to_speech_api():
    """语音合成API端点"""
    try:
        data = request.get_json()
        text = data.get('text', '').strip()
        voice = data.get('voice', 'zh-CN-XiaoxiaoNeural')
        
        if not text:
            return jsonify({"error": "文本内容不能为空"}), 400
        
        # 执行语音合成
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        mp3_buffer = loop.run_until_complete(text_to_speech(text, voice))
        loop.close()
        
        # 返回音频文件
        mp3_buffer.seek(0)
        return send_file(
            mp3_buffer,
            mimetype='audio/mpeg'
        )
    except Exception as e:
        return jsonify({"error": f"语音合成失败：{str(e)}"}), 500

# 主函数
if __name__ == "__main__":
    # 初始化Vosk模型
    init_vosk_model()
    
    # 初始化pygame
    pygame.init()
    
    print("\n=== 语音服务API启动 ===")
    print(f"服务地址：http://localhost:5000")
    print(f"健康检查：http://localhost:5000/health")
    print(f"LLM对话：POST http://localhost:5000/api/chat")
    print(f"语音识别：POST http://localhost:5000/api/speech-to-text")
    print(f"语音合成：POST http://localhost:5000/api/text-to-speech")
    print("\n按 Ctrl+C 停止服务")
    
    # 启动Flask服务
    app.run(host='0.0.0.0', port=5000, debug=True)
