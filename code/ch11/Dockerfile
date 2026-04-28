# Computer Use Agent Docker 环境
# 提供虚拟显示、浏览器和操作工具

FROM python:3.11-slim

# 安装虚拟显示、浏览器和截图/操作工具
RUN apt-get update && apt-get install -y \
    xvfb \
    firefox-esr \
    scrot \
    xdotool \
    xclip \
    && rm -rf /var/lib/apt/lists/*

# 安装 Python 依赖
RUN pip install --no-cache-dir anthropic Pillow

WORKDIR /app
COPY computer_use_agent.py .

# 创建输出目录
RUN mkdir -p /app/output

# 设置虚拟显示环境变量
ENV DISPLAY=:99

# 启动虚拟显示并运行 Agent 脚本
CMD ["bash", "-c", "Xvfb :99 -screen 0 1280x800x24 & sleep 1 && python computer_use_agent.py"]
