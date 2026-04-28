"""
第 4 章 配套代码：多工具 Agent

本脚本实现一个完整的多工具 Agent，包含三个工具：
  - get_weather: 查询天气（模拟数据）
  - calculate: 安全的数学计算
  - search_knowledge: 知识库搜索（模拟数据）

运行方式：
  export ANTHROPIC_API_KEY="你的密钥"
  python3 multi_tool_agent.py

依赖：
  pip install anthropic
"""

import ast
import json
import math
import operator

import anthropic

# ============================================================
# 1. 工具定义（JSON Schema 格式）
# ============================================================

TOOLS = [
    {
        "name": "get_weather",
        "description": (
            "查询指定城市的当前天气信息，包括气温、湿度和天气状况。"
            "当用户询问天气、气温、是否下雨等问题时使用此工具。"
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "city": {
                    "type": "string",
                    "description": "要查询的城市名称，例如 '北京'、'上海'、'广州'",
                }
            },
            "required": ["city"],
        },
    },
    {
        "name": "calculate",
        "description": (
            "计算数学表达式的结果。当需要精确的数学计算时使用此工具。"
            "支持加减乘除、乘方以及 sqrt/abs/sin/cos 等数学函数。"
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "expression": {
                    "type": "string",
                    "description": "数学表达式，例如 '2 + 3 * 4'、'sqrt(144)'、'2 ** 10'",
                }
            },
            "required": ["expression"],
        },
    },
    {
        "name": "search_knowledge",
        "description": (
            "在知识库中搜索相关信息。当用户询问百科知识、概念解释、"
            "历史事件等事实性问题时使用此工具。"
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "搜索的关键词或问题",
                }
            },
            "required": ["query"],
        },
    },
]

# ============================================================
# 2. 工具实现
# ============================================================

# --- 模拟天气数据 ---
MOCK_WEATHER = {
    "北京": {"city": "北京", "condition": "晴", "temp_c": 22, "humidity": 45},
    "上海": {"city": "上海", "condition": "多云", "temp_c": 26, "humidity": 72},
    "广州": {"city": "广州", "condition": "雷阵雨", "temp_c": 31, "humidity": 88},
    "深圳": {"city": "深圳", "condition": "阴", "temp_c": 29, "humidity": 80},
    "成都": {"city": "成都", "condition": "小雨", "temp_c": 18, "humidity": 90},
}

# --- 模拟知识库 ---
MOCK_KNOWLEDGE = {
    "flow matching": "Flow Matching 是一种生成模型训练方法，通过学习从噪声到数据的向量场来生成样本。",
    "扩散模型": "扩散模型（Diffusion Model）通过逐步添加噪声再逐步去噪的过程来生成数据。代表工作有 DDPM。",
    "transformer": "Transformer 是一种基于自注意力机制的神经网络架构，由 Vaswani 等人在 2017 年提出。",
    "agent": "AI Agent 是一种能自主感知环境、做出决策并执行行动的智能体系统。",
    "vae": "变分自编码器（VAE）是一种生成模型，通过编码器-解码器结构和变分推断来学习数据的潜在表示。",
}


def get_weather(city: str) -> str:
    """查询天气（使用模拟数据）。"""
    weather = MOCK_WEATHER.get(city)
    if weather is None:
        return f"未找到城市 '{city}' 的天气数据。支持的城市：{', '.join(MOCK_WEATHER.keys())}"
    return f"{weather['city']} | {weather['condition']} | 气温: {weather['temp_c']}°C | 湿度: {weather['humidity']}%"


def calculate(expression: str) -> str:
    """
    安全地计算数学表达式。
    使用 AST 解析而非 eval()，只允许数值运算和白名单内的数学函数。
    """
    SAFE_OPS = {
        ast.Add: operator.add,
        ast.Sub: operator.sub,
        ast.Mult: operator.mul,
        ast.Div: operator.truediv,
        ast.Pow: operator.pow,
        ast.Mod: operator.mod,
    }
    SAFE_FUNCS = {
        "sqrt": math.sqrt,
        "abs": abs,
        "sin": math.sin,
        "cos": math.cos,
        "tan": math.tan,
        "log": math.log,
        "ceil": math.ceil,
        "floor": math.floor,
    }

    def _eval_node(node):
        # 数字字面量
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
            return node.value
        # 二元运算
        if isinstance(node, ast.BinOp):
            left = _eval_node(node.left)
            right = _eval_node(node.right)
            op_func = SAFE_OPS.get(type(node.op))
            if op_func is None:
                raise ValueError(f"不支持的运算符: {type(node.op).__name__}")
            return op_func(left, right)
        # 一元负号
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
            return -_eval_node(node.operand)
        # 函数调用（白名单）
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            func = SAFE_FUNCS.get(node.func.id)
            if func is None:
                raise ValueError(f"不支持的函数: {node.func.id}")
            args = [_eval_node(a) for a in node.args]
            return func(*args)
        raise ValueError(f"不支持的表达式节点: {ast.dump(node)}")

    try:
        tree = ast.parse(expression, mode="eval")
        result = _eval_node(tree.body)
        # 格式化结果：整数不显示小数点
        if isinstance(result, float) and result == int(result):
            return str(int(result))
        return str(result)
    except (SyntaxError, ValueError) as e:
        return f"计算错误: {e}"


def search_knowledge(query: str) -> str:
    """在模拟知识库中搜索（简单关键词匹配）。"""
    query_lower = query.lower()
    results = []
    for key, value in MOCK_KNOWLEDGE.items():
        if query_lower in key.lower() or key.lower() in query_lower:
            results.append(value)
    if not results:
        return f"未找到与 '{query}' 相关的知识条目。"
    return "\n".join(results)


# ============================================================
# 3. 工具执行分发
# ============================================================

TOOL_FUNCTIONS = {
    "get_weather": lambda args: get_weather(**args),
    "calculate": lambda args: calculate(**args),
    "search_knowledge": lambda args: search_knowledge(**args),
}


def execute_tool(tool_name: str, tool_input: dict) -> str:
    """
    执行指定工具并返回结果字符串。
    所有异常都被捕获并转化为错误信息返回给模型。
    """
    func = TOOL_FUNCTIONS.get(tool_name)
    if func is None:
        return f"错误：未知工具 '{tool_name}'"
    try:
        return func(tool_input)
    except TypeError as e:
        return f"参数错误: {e}"
    except Exception as e:
        return f"工具执行失败: {type(e).__name__}: {e}"


# ============================================================
# 4. Agent 主循环
# ============================================================

SYSTEM_PROMPT = "你是一个有用的中文助手。你可以查询天气、进行数学计算、搜索知识库。请用中文回复。"


def agent_loop(client: anthropic.Anthropic, user_message: str) -> str:
    """
    Agent 主循环：
    1. 把用户消息发给模型
    2. 如果模型请求调用工具，执行工具并把结果送回
    3. 重复直到模型给出最终文本回复
    """
    messages = [{"role": "user", "content": user_message}]
    max_iterations = 10  # 防止无限循环

    for _ in range(max_iterations):
        # 调用模型
        response = client.messages.create(
            model="claude-sonnet-4-20250514",
            max_tokens=1024,
            system=SYSTEM_PROMPT,
            tools=TOOLS,
            messages=messages,
        )

        # 检查是否有工具调用
        tool_use_blocks = [b for b in response.content if b.type == "tool_use"]

        if not tool_use_blocks:
            # 没有工具调用，提取文本作为最终回复
            text_parts = [b.text for b in response.content if b.type == "text"]
            return "\n".join(text_parts)

        # 执行所有工具调用
        tool_results = []
        for block in tool_use_blocks:
            print(f"  [调用工具] {block.name}({json.dumps(block.input, ensure_ascii=False)})")
            result = execute_tool(block.name, block.input)
            print(f"  [工具结果] {result}")
            tool_results.append(
                {
                    "type": "tool_result",
                    "tool_use_id": block.id,
                    "content": result,
                }
            )

        # 将 assistant 回复和工具结果加入消息历史
        messages.append({"role": "assistant", "content": response.content})
        messages.append({"role": "user", "content": tool_results})

        # 如果 stop_reason 是 end_turn 且有文本内容，也应该返回
        if response.stop_reason == "end_turn":
            text_parts = [b.text for b in response.content if b.type == "text"]
            if text_parts:
                return "\n".join(text_parts)

    return "错误：达到最大工具调用轮次限制。"


# ============================================================
# 5. 主程序
# ============================================================

def main():
    client = anthropic.Anthropic()  # 从 ANTHROPIC_API_KEY 环境变量读取密钥

    # 测试用例
    test_queries = [
        "北京今天气温多少？如果气温乘以 2 是多少？",
        "帮我查一下什么是扩散模型。",
        "上海和广州哪个更热？温差是多少度？",
        "计算 sqrt(144) + 2 ** 10 的结果。",
    ]

    print("=" * 60)
    print("多工具 Agent 演示")
    print("=" * 60)

    for query in test_queries:
        print(f"\n用户: {query}\n")
        answer = agent_loop(client, query)
        print(f"\n助手: {answer}")
        print("-" * 60)

    # 交互模式
    print("\n进入交互模式（输入 'quit' 退出）：\n")
    while True:
        user_input = input("用户: ").strip()
        if user_input.lower() in ("quit", "exit", "q"):
            print("再见！")
            break
        if not user_input:
            continue
        print()
        answer = agent_loop(client, user_input)
        print(f"\n助手: {answer}\n")


if __name__ == "__main__":
    main()
