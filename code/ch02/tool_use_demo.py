"""
第 2 章配套代码：最小 Tool Use 示例

演示 Claude API 的 Tool Use（工具调用）完整流程：
1. 定义工具（get_weather）
2. 发送用户消息，让模型判断是否需要调用工具
3. 如果模型请求工具调用，执行工具并把结果回传
4. 模型根据工具结果生成最终自然语言回复

运行前准备：
    pip install anthropic
    export ANTHROPIC_API_KEY="你的API密钥"

运行：
    python tool_use_demo.py
"""

import json
import anthropic

# ============================================================
# 第一步：模拟工具实现
# 在真实场景中，这里会调用天气 API；这里用硬编码数据演示流程
# ============================================================

MOCK_WEATHER_DATA = {
    "北京": {"temp": 22, "condition": "晴", "humidity": 45, "wind": "西北风 3 级"},
    "上海": {"temp": 26, "condition": "多云", "humidity": 68, "wind": "东南风 2 级"},
    "广州": {"temp": 30, "condition": "雷阵雨", "humidity": 85, "wind": "南风 4 级"},
}


def get_weather(city: str) -> str:
    """模拟天气查询工具。返回指定城市的天气信息字符串。"""
    data = MOCK_WEATHER_DATA.get(city)
    if data is None:
        return f"抱歉，暂无 {city} 的天气数据"
    return f"{city}，{data['condition']}，{data['temp']}°C，湿度 {data['humidity']}%，{data['wind']}"


# ============================================================
# 第二步：定义工具的 JSON Schema（告诉模型有哪些工具可用）
# ============================================================

tools = [
    {
        "name": "get_weather",
        "description": "获取指定城市的当前天气信息，包括温度、天气状况、湿度和风力",
        "input_schema": {
            "type": "object",
            "properties": {
                "city": {
                    "type": "string",
                    "description": "城市名称，如'北京'、'上海'、'广州'"
                }
            },
            "required": ["city"]
        }
    }
]

# ============================================================
# 第三步：工具调用分发器
# 根据模型返回的工具名称，调用对应的 Python 函数
# ============================================================

TOOL_FUNCTIONS = {
    "get_weather": lambda input_data: get_weather(input_data["city"]),
}


def process_tool_call(tool_name: str, tool_input: dict) -> str:
    """根据工具名称执行对应函数，返回结果字符串。"""
    func = TOOL_FUNCTIONS.get(tool_name)
    if func is None:
        return f"未知工具: {tool_name}"
    return func(tool_input)


# ============================================================
# 第四步：主流程——完整的 Tool Use 循环
# ============================================================

def main():
    client = anthropic.Anthropic()  # 自动读取 ANTHROPIC_API_KEY 环境变量

    user_message = "北京今天天气怎么样？适合出去运动吗？"
    print(f"用户: {user_message}\n")

    # 构建初始消息列表
    messages = [
        {"role": "user", "content": user_message}
    ]

    # --- 第一次 API 调用：模型判断是否需要工具 ---
    response = client.messages.create(
        model="claude-sonnet-4-20250514",
        max_tokens=1024,
        tools=tools,
        messages=messages,
    )

    # 检查 stop_reason，判断模型是否请求工具调用
    # stop_reason == "tool_use" 表示模型想调用工具
    # stop_reason == "end_turn" 表示模型直接给出了回复（不需要工具）
    if response.stop_reason == "end_turn":
        # 模型直接回复，无需工具调用
        for block in response.content:
            if hasattr(block, "text"):
                print(f"最终回复: {block.text}")
        return

    # --- 处理 tool_use 请求 ---
    # response.content 可能包含多个块：文本块（模型的思考）+ tool_use 块
    assistant_content = response.content

    for block in assistant_content:
        if block.type == "tool_use":
            tool_name = block.name
            tool_input = block.input
            tool_use_id = block.id

            print(f"模型请求调用工具: {tool_name}({json.dumps(tool_input, ensure_ascii=False)})")

            # 执行工具
            result = process_tool_call(tool_name, tool_input)
            print(f"工具返回: {result}\n")

    # --- 第二次 API 调用：把工具结果回传给模型 ---
    # 将模型的回复（包含 tool_use）和工具结果添加到消息列表
    messages.append({"role": "assistant", "content": assistant_content})

    # 构建 tool_result 消息
    # 注意：如果有多个 tool_use，需要为每个都返回对应的 tool_result
    tool_results = []
    for block in assistant_content:
        if block.type == "tool_use":
            result = process_tool_call(block.name, block.input)
            tool_results.append({
                "type": "tool_result",
                "tool_use_id": block.id,
                "content": result,
            })

    messages.append({"role": "user", "content": tool_results})

    # 第二次调用：模型根据工具结果生成最终回复
    final_response = client.messages.create(
        model="claude-sonnet-4-20250514",
        max_tokens=1024,
        tools=tools,
        messages=messages,
    )

    # 提取并打印最终回复
    for block in final_response.content:
        if hasattr(block, "text"):
            print(f"最终回复: {block.text}")


if __name__ == "__main__":
    main()
