一、项目简介
一款面向糖尿病患者的健康管理开源软件，聚焦糖尿病日常管理与健康辅助需求，仅用于学习研究与技术交流。
依托 RAG 技术 实现专业健康答疑，结合语音交互提升使用便捷性。核心功能包括：
系统安全登录 / 注册
RAG 知识库驱动的智能对话咨询
语音输入 / 输出交互
多维度 RAG 知识库检索
健康档案记录归档、筛选及导出
项目开源供学习、交流与二次优化，欢迎开发者参与贡献，共同完善功能。
二、技术栈
后端：Java + Spring Boot
构建工具：Maven
语音识别：Vosk 离线语音模型
AI 知识库：RAG（检索增强生成）
前端：HTML + CSS + JavaScript（静态页面）
三、快速开始
1. 环境要求
JDK 11+
Maven 3.6+
Python 3.8+（用于语音服务）
2. 本地运行步骤
克隆项目到本地
bash
运行
git clone https://github.com/xiaobaixun123456/Diabetes-Assistant.git
进入项目目录
bash
运行
cd Diabetes-Assistant
使用 Maven 构建项目
bash
运行
mvn clean package -DskipTests
启动 Spring Boot 应用
bash
运行
java -jar target/xxx.jar
注意：将 xxx.jar 替换为实际生成的 jar 包名称
（可选）启动语音服务
bash
运行
# 安装 Python 依赖
pip install -r src/main/resources/requirements.txt
# 运行语音服务脚本
python src/main/resources/voice_service_api.py
四、项目结构
plaintext
Diabetes-Assistant/
├── src/                     # 核心源代码
│   ├── main/
│   │   ├── java/            # Java 后端代码
│   │   └── resources/       # 配置文件、静态页面、语音脚本
│   └── test/                # 单元测试
├── .gitignore               # Git 忽略文件配置
├── pom.xml                  # Maven 项目配置
└── README.md                # 项目说明文档
