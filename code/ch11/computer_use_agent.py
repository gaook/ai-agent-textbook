"""
Computer Use Agent —— 浏览器自动化示例

在 Docker 容器中通过 Claude 的 Computer Use 能力
自动操作浏览器搜索关键词并截图保存结果。

运行方式：
    docker build -t computer-use-agent .
    docker run -e ANTHROPIC_API_KEY=$ANTHROPIC_API_KEY computer-use-agent

也可以指定搜索关键词：
    docker run -e ANTHROPIC_API_KEY=$ANTHROPIC_API_KEY \
               -e SEARCH_QUERY="机器学习入门" \
               computer-use-agent
"""

import anthropic
import base64
import subprocess
import time
import json
import sys
import os

# ── 配置 ─────────────────────────────────────────────

SEARCH_QUERY = os.environ.get("SEARCH_QUERY", "Python programming tutorial")
DISPLAY_WIDTH = 1280
DISPLAY_HEIGHT = 800
MAX_STEPS = 15    # 最大操作步数，防止无限循环
OUTPUT_DIR = "/app/output"

# ── 屏幕操作工具 ──────────────────────────────────────


def take_screenshot() -> str:
    """截取屏幕并返回 base64 编码的 PNG。"""
    path = "/tmp/screenshot.png"
    subprocess.run(
        ["scrot", "--overwrite", path],
        env={**os.environ, "DISPLAY": ":99"},
        check=True,
    )
    with open(path, "rb") as f:
        return base64.standard_b64encode(f.read()).decode()


def execute_action(action: str, **params):
    """通过 xdotool 执行鼠标和键盘操作。"""
    env = {**os.environ, "DISPLAY": ":99"}

    if action == "screenshot":
        return  # 截图在 take_screenshot() 中处理

    elif action == "mouse_move":
        x, y = params["coordinate"]
        subprocess.run(["xdotool", "mousemove", str(x), str(y)], env=env)

    elif action == "left_click":
        x, y = params["coordinate"]
        subprocess.run(["xdotool", "mousemove", str(x), str(y)], env=env)
        subprocess.run(["xdotool", "click", "1"], env=env)

    elif action == "right_click":
        x, y = params["coordinate"]
        subprocess.run(["xdotool", "mousemove", str(x), str(y)], env=env)
        subprocess.run(["xdotool", "click", "3"], env=env)

    elif action == "double_click":
        x, y = params["coordinate"]
        subprocess.run(["xdotool", "mousemove", str(x), str(y)], env=env)
        subprocess.run(["xdotool", "click", "--repeat", "2", "1"], env=env)

    elif action == "left_click_drag":
        sx, sy = params.get("start_coordinate", params.get("coordinate", [0, 0]))
        ex, ey = params["coordinate"]
        subprocess.run(["xdotool", "mousemove", str(sx), str(sy)], env=env)
        subprocess.run(
            ["xdotool", "mousedown", "1", "mousemove", str(ex), str(ey), "mouseup", "1"],
            env=env,
        )

    elif action == "type":
        text = params["text"]
        subprocess.run(["xdotool", "type", "--delay", "50", text], env=env)

    elif action == "key":
        key_combo = params["text"]
        subprocess.run(["xdotool", "key", key_combo], env=env)

    elif action == "scroll":
        x, y = params["coordinate"]
        direction = params["direction"]
        amount = params.get("amount", 3)
        subprocess.run(["xdotool", "mousemove", str(x), str(y)], env=env)
        button = "4" if direction == "up" else "5"
        for _ in range(amount):
            subprocess.run(["xdotool", "click", button], env=env)

    else:
        print(f"  ⚠️ 未知操作类型: {action}")
        return

    time.sleep(0.5)  # 等待界面响应


# ── Agent 主循环 ───────────────────────────────────────


def run_agent():
    """运行 Computer Use Agent 的主循环。"""
    client = anthropic.Anthropic()
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    # 启动浏览器
    print("启动浏览器...")
    subprocess.Popen(
        ["firefox", "--no-remote", "about:blank"],
        env={**os.environ, "DISPLAY": ":99"},
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    time.sleep(3)  # 等待浏览器启动

    # 定义 computer 工具
    tools = [{
        "type": "computer_20241022",
        "name": "computer",
        "display_width_px": DISPLAY_WIDTH,
        "display_height_px": DISPLAY_HEIGHT,
    }]

    # 初始消息
    messages = [{
        "role": "user",
        "content": (
            f"请在浏览器中完成以下任务：\n"
            f"1. 在地址栏中输入 https://www.google.com 并打开\n"
            f"2. 在搜索框中输入 '{SEARCH_QUERY}' 并搜索\n"
            f"3. 等待结果加载完成后，告诉我搜索完成了\n"
            f"请先截取屏幕查看当前状态。"
        ),
    }]

    print(f"任务：搜索 '{SEARCH_QUERY}'")
    print("=" * 50)

    for step in range(MAX_STEPS):
        # 调用 Claude API
        response = client.messages.create(
            model="claude-sonnet-4-20250514",
            max_tokens=1024,
            tools=tools,
            messages=messages,
        )

        # 将 assistant 回复加入消息历史
        assistant_content = response.content
        messages.append({"role": "assistant", "content": assistant_content})

        # 输出模型的文本思考
        for block in assistant_content:
            if hasattr(block, "text"):
                print(f"\n[第 {step+1} 步 - 思考] {block.text}")

        # 收集工具调用
        tool_use_blocks = [
            b for b in assistant_content if b.type == "tool_use"
        ]

        # 没有工具调用 → 任务完成
        if not tool_use_blocks:
            print("\n任务完成。")
            final_screenshot = take_screenshot()
            final_path = f"{OUTPUT_DIR}/final_result.png"
            with open(final_path, "wb") as f:
                f.write(base64.standard_b64decode(final_screenshot))
            print(f"最终截图已保存到 {final_path}")
            break

        # 执行每个工具调用并收集结果
        tool_results = []
        for tool_block in tool_use_blocks:
            action = tool_block.input.get("action", "screenshot")

            # 打印操作信息
            info = f"[第 {step+1} 步 - 操作] {action}"
            if "coordinate" in tool_block.input:
                info += f" @ {tool_block.input['coordinate']}"
            if "text" in tool_block.input and action in ("type", "key"):
                info += f" -> '{tool_block.input['text']}'"
            print(info)

            # 执行操作
            execute_action(action, **tool_block.input)

            # 截图
            screenshot_b64 = take_screenshot()

            # 保存每步截图（用于调试）
            step_path = f"{OUTPUT_DIR}/step_{step+1}.png"
            with open(step_path, "wb") as f:
                f.write(base64.standard_b64decode(screenshot_b64))

            # 构建 tool_result
            tool_results.append({
                "type": "tool_result",
                "tool_use_id": tool_block.id,
                "content": [{
                    "type": "image",
                    "source": {
                        "type": "base64",
                        "media_type": "image/png",
                        "data": screenshot_b64,
                    },
                }],
            })

        messages.append({"role": "user", "content": tool_results})

        # 检查是否是最终回复
        if response.stop_reason == "end_turn":
            print("\n任务完成。")
            break
    else:
        print(f"\n⚠️ 达到最大步数 {MAX_STEPS}，任务可能未完成。")

    print("=" * 50)
    print(f"共执行 {min(step + 1, MAX_STEPS)} 步操作")
    print(f"截图保存在 {OUTPUT_DIR}/ 目录中")


if __name__ == "__main__":
    run_agent()
