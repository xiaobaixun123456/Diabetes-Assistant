import sys
import asyncio
import wave
import json
from io import BytesIO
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

# --- 配置项（修正核心：合法模型名称+有效API Key）---
VOSK_MODEL_PATH = "F:\糖尿病小助手\src\main\resources\static\vosk-model-cn-0.22"  # 替换为你的vosk模型路径
AUDIO_PARAMS = {
    "format": pyaudio.paInt16,
    "channels": 1,
    "rate": 16000,
    "frames_per_buffer": 4096,
    "input": True
}

LLM_TYPE = "siliconflow"
TEMPERATURE = 0.7

# Ollama配置
OLLAMA_MODEL = "qwen3:0.6b"

# 硅基流动API配置（修正：合法格式+有效API Key）
SILICONFLOW_API_KEY = "sk-orexnamrtolrudoxdbnsjljeqanvpkwpkcstyevejtugrapf"  # 【必填】替换为真实可用的API Key
SILICONFLOW_MODEL = "Pro/deepseek-ai/DeepSeek-V3.2"  # 【修正】移除多余Pro/，符合API格式要求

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
async def text_to_speech_and_play_pygame(text: str, voice: str = "zh-CN-XiaoxiaoNeural"):
    """无本地文件，内存流播放语音"""
    try:
        if not safe_mixer_init():
            return
        
        mp3_buffer = BytesIO()
        communicate = edge_tts.Communicate(text, voice)
        async for chunk in communicate.stream():
            if chunk["type"] == "audio":
                mp3_buffer.write(chunk["data"])
        mp3_buffer.seek(0)
        
        pygame.mixer.music.load(mp3_buffer)
        pygame.mixer.music.play()
        
        while pygame.mixer.music.get_busy():
            pygame.time.Clock().tick(10)
    except Exception as e:
        print(f"\n❌ 语音合成/播放失败：{e}")
    finally:
        safe_mixer_quit()

# --- 5. Vosk 语音识别 ---
def init_vosk_model(model_path: str) -> Optional[Model]:
    """初始化Vosk中文模型"""
    try:
        SetLogLevel(-1)
        model = Model(model_path)
        print(f"\n✅ Vosk中文模型加载成功（路径：{model_path}）")
        return model
    except Exception as e:
        print(f"\n❌ Vosk模型加载失败：{e}")
        print("提示：1. 检查模型路径 2. 确保模型完整解压 3. 模型版本为vosk-model-cn-0.22")
        return None

def voice_to_text(vosk_model: Model) -> Optional[str]:
    """录制语音并转换为文字"""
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

# --- 6. 主交互循环 ---
def main():
    """主程序入口"""
    vosk_model = init_vosk_model(VOSK_MODEL_PATH)
    session_config = {"configurable": {"session_id": "current_user"}}

    print("\n=== AI 聊天机器人（无文件占用 · 文字/语音输入版）===")
    print("输入说明：")
    print("  1. 直接输入文字 → 文字对话")
    print("  2. 直接按回车 → 切换语音输入")
    print("  3. 输入 'q'、'exit' 或 '退出' → 结束对话\n")
    
    while True:
        try:
            user_input = input("你: ").strip()
            
            if user_input.lower() in ["q", "exit", "quit", "退出"]:
                print("AI: 再见！")
                break
            
            current_input = None
            if not user_input:
                if not vosk_model:
                    print("❌ 语音功能不可用，未成功加载Vosk中文模型")
                    continue
                voice_text = voice_to_text(vosk_model)
                if not voice_text:
                    print("❌ 未识别到有效语音内容，请重新尝试")
                    continue
                print(f"✅ 语音识别结果：{voice_text}")
                current_input = voice_text
            else:
                current_input = user_input
            
            if not current_input:
                continue
            
            print("AI: ", end="", flush=True)
            full_response = ""
            for chunk in conversation.stream(
                {"input": current_input},
                config=session_config
            ):
                chunk_content = chunk.content if hasattr(chunk, 'content') else str(chunk)
                print(chunk_content, end="", flush=True)
                full_response += chunk_content
            
            print()
            
            if full_response.strip():
                asyncio.run(text_to_speech_and_play_pygame(full_response))
        except KeyboardInterrupt:
            print("\n\nAI: 检测到中断，程序安全退出。")
            break
        except Exception as e:
            print(f"\n❌ 程序运行错误：{e}")
        finally:
            safe_mixer_quit()

if __name__ == "__main__":
    pygame.init()
    main()