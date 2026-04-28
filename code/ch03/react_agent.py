"""
第 3 章配套代码：手写 ReAct Agent

功能说明：
    使用 Python + Anthropic SDK 实现一个完整的 ReAct（Reasoning + Acting）循环。
    Agent 能够通过多轮"思考→行动→观察"来回答需要多步推理的复杂问题。

工具列表：
    1. search    — 模拟搜索引擎，查询天气、百科等实时信息
    2. calculate — 数学计算器，执行算术表达式
    3. query_database — 模拟数据库查询

运行方式：
    1. 设置环境变量 ANTHROPIC_API_KEY
    2. pip install anthropic
    3. python react_agent.py

注意：本代码中的搜索和数据库查询使用模拟数据，方便离线运行和学习。
      实际项目中应替换为真实的 API 调用。
"""

import anthropic
import json
import re

# ── 初始化 Anthropic 客户端 ────────────────────────────────────
# 会自动读取环境变量 ANTHROPIC_API_KEY
client = anthropic.Anthropic()

MODEL = "claude-sonnet-4-20250514"

# ══════════════════════════════════════════════════════════════
#  第一部分：工具定义（JSON Schema 格式，供模型理解工具功能）
# ══════════════════════════════════════════════════════════════

tools = [
    {
        "name": "search",
        "description": "搜索引擎，用于查询实时信息，如天气、新闻、百科知识等。返回搜索结果摘要。",
        "input_schema": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "搜索关键词，例如：'北京 今天 天气'"
                }
            },
            "required": ["query"]
        }
    },
    {
        "name": "calculate",
        "description": "数学计算器，执行算术运算。支持加减乘除、幂运算、括号等。",
        "input_schema": {
            "type": "object",
            "properties": {
                "expression": {
                    "type": "string",
                    "description": "数学表达式，例如：'22 * 9 / 5 + 32'"
                }
            },
            "required": ["expression"]
        }
    },
    {
        "name": "query_database",
        "description": "查询数据库，获取结构化数据。支持类 SQL 查询语句。",
        "input_schema": {
            "type": "object",
            "properties": {
                "sql": {
                    "type": "string",
                    "description": "SQL 查询语句，例如：'SELECT * FROM cities WHERE country = \"中国\"'"
                }
            },
            "required": ["sql"]
        }
    },
]


# ══════════════════════════════════════════════════════════════
#  第二部分：工具执行函数（模拟实现）
# ══════════════════════════════════════════════════════════════

def mock_search(query: str) -> str:
    """
    模拟搜索引擎。
    根据查询关键词返回预设的结果，便于离线演示。
    实际项目中可接入 Google Search API、Bing API 等。
    """
    query_lower = query.lower()

    # 天气相关查询的模拟数据
    if "北京" in query and ("天气" in query or "气温" in query):
        return (
            "北京今日天气：晴，当前气温 22°C，体感温度 20°C，"
            "湿度 45%，东北风 3 级。今日最高 25°C，最低 14°C。"
        )
    elif "纽约" in query and ("天气" in query or "气温" in query or "weather" in query_lower):
        return (
            "纽约今日天气：多云，当前气温 65°F (18.3°C)，"
            "体感温度 63°F，湿度 60%，西南风 8 mph。"
            "今日最高 70°F，最低 55°F。"
        )
    elif "上海" in query and ("天气" in query or "气温" in query):
        return (
            "上海今日天气：阴转小雨，当前气温 19°C，"
            "湿度 75%，东风 4 级。今日最高 21°C，最低 16°C。"
        )
    elif "人口" in query and "北京" in query:
        return "北京市常住人口约 2189 万人（2023 年数据）。"
    elif "人口" in query and "上海" in query:
        return "上海市常住人口约 2487 万人（2023 年数据）。"
    elif "GDP" in query or "gdp" in query_lower:
        return (
            "2023 年中国 GDP 排名前三城市：上海 47218 亿元、"
            "北京 43760 亿元、深圳 34606 亿元。"
        )
    else:
        return f"未找到与 '{query}' 相关的结果。请尝试更具体的关键词。"


def safe_calculate(expression: str) -> str:
    """
    安全的数学计算器。
    只允许数字和基本运算符，防止任意代码执行。
    实际项目中建议使用 sympy 或 numexpr 等安全计算库。
    """
    # 只允许数字、运算符、小数点、括号和空格
    allowed_pattern = r'^[\d\s\+\-\*/\.\(\)]+$'
    if not re.match(allowed_pattern, expression):
        return f"错误：表达式包含不允许的字符。只支持数字和 +-*/ 运算符。"

    try:
        result = eval(expression)  # 经过白名单过滤后的安全 eval
        # 如果结果是浮点数，保留合理的小数位数
        if isinstance(result, float):
            return str(round(result, 4))
        return str(result)
    except Exception as e:
        return f"计算错误：{e}"


def mock_query_database(sql: str) -> str:
    """
    模拟数据库查询。
    返回预设的结构化数据。实际项目中接入 SQLite、PostgreSQL 等。
    """
    sql_lower = sql.lower()

    if "cities" in sql_lower or "城市" in sql_lower:
        return json.dumps({
            "columns": ["city", "country", "population_million", "area_km2"],
            "rows": [
                ["北京", "中国", 21.89, 16410],
                ["上海", "中国", 24.87, 6341],
                ["纽约", "美国", 8.34, 783],
                ["东京", "日本", 13.96, 2194],
            ]
        }, ensure_ascii=False, indent=2)
    elif "temperature" in sql_lower or "气温" in sql_lower:
        return json.dumps({
            "columns": ["city", "temp_celsius", "temp_fahrenheit"],
            "rows": [
                ["北京", 22, 71.6],
                ["纽约", 18.3, 65],
            ]
        }, ensure_ascii=False, indent=2)
    else:
        return f"查询返回 0 行结果。"


def execute_tool(name: str, input_data: dict) -> str:
    """
    工具调度器：根据工具名称调用对应的执行函数。
    """
    if name == "search":
        return mock_search(input_data["query"])
    elif name == "calculate":
        return safe_calculate(input_data["expression"])
    elif name == "query_database":
        return mock_query_database(input_data["sql"])
    else:
        return f"未知工具：{name}"


# ══════════════════════════════════════════════════════════════
#  第三部分：ReAct Agent 核心循环
# ══════════════════════════════════════════════════════════════

# 系统提示词：引导模型按照 ReAct 模式工作
SYSTEM_PROMPT = """\
你是一个善于多步推理的智能助手。

在回答用户问题时，请遵循以下原则：
1. 在调用工具之前，先简要说明你的思考过程（Thought），包括：
   - 当前已知信息
   - 还需要获取什么信息
   - 下一步计划
2. 每次只调用必要的工具（Action），避免冗余操作。
3. 仔细阅读工具返回的结果（Observation），确认信息准确。
4. 当你收集到足够信息后，给出清晰、完整的最终回答。

记住：准确性比速度更重要。如果中间结果不符合预期，可以调整策略重试。
"""


def react_agent(user_question: str, max_turns: int = 10) -> str:
    """
    ReAct Agent 主循环。

    流程：
        1. 将用户问题发送给模型
        2. 检查模型返回的 stop_reason
           - 如果是 "end_turn"：模型给出了最终回答，循环结束
           - 如果是 "tool_use"：模型请求调用工具，继续循环
        3. 执行模型请求的工具，将结果追加到消息历史
        4. 重复步骤 1-3，直到得到最终回答或达到最大轮次

    参数：
        user_question: 用户的问题
        max_turns: 最大循环轮次（防止无限循环）

    返回：
        模型的最终文本回答
    """
    # 初始化消息历史
    messages = [{"role": "user", "content": user_question}]

    print("=" * 60)
    print(f"用户提问: {user_question}")
    print("=" * 60)

    for turn in range(1, max_turns + 1):
        # ── 调用模型 ──────────────────────────────────────────
        response = client.messages.create(
            model=MODEL,
            max_tokens=4096,
            system=SYSTEM_PROMPT,
            tools=tools,
            messages=messages,
        )

        # ── 检查是否结束 ──────────────────────────────────────
        if response.stop_reason == "end_turn":
            # 模型认为可以给出最终回答了
            final_text = ""
            for block in response.content:
                if block.type == "text":
                    final_text += block.text
            print(f"\n── 最终回答 {'─' * 44}")
            print(final_text)
            print("=" * 60)
            return final_text

        # ── 处理工具调用 ────────────────────────────────────────
        print(f"\n── 第 {turn} 轮 {'─' * 46}")

        # 先打印模型的思考过程（text 块）
        for block in response.content:
            if block.type == "text" and block.text.strip():
                print(f"  💭 思考: {block.text.strip()}")

        # 将助手的完整回复加入消息历史
        messages.append({
            "role": "assistant",
            "content": response.content,
        })

        # 执行所有工具调用，收集结果
        tool_results = []
        for block in response.content:
            if block.type == "tool_use":
                tool_name = block.name
                tool_input = block.input
                tool_id = block.id

                print(f"  🔧 调用工具: {tool_name}({json.dumps(tool_input, ensure_ascii=False)})")

                # 执行工具
                result = execute_tool(tool_name, tool_input)
                print(f"  📎 结果: {result[:200]}{'...' if len(result) > 200 else ''}")

                tool_results.append({
                    "type": "tool_result",
                    "tool_use_id": tool_id,
                    "content": result,
                })

        # 将工具结果作为 user 消息追加（这是 Anthropic API 的约定）
        messages.append({
            "role": "user",
            "content": tool_results,
        })

    # 达到最大轮次仍未完成
    print("\n⚠️ 达到最大轮次限制，Agent 未能给出最终回答。")
    return "达到最大轮次限制，未能完成任务。"


# ══════════════════════════════════════════════════════════════
#  第四部分：测试用例
# ══════════════════════════════════════════════════════════════

def main():
    """运行几个测试问题，演示 ReAct Agent 的多步推理过程。"""

    # 测试问题 1：需要多步搜索 + 计算（贯穿示例）
    print("\n" + "🔹" * 30)
    print("测试 1：天气比较（多步搜索 + 计算）")
    print("🔹" * 30)
    react_agent(
        "北京今天的气温是多少摄氏度？换算成华氏度后，比纽约高还是低？"
    )

    # 测试问题 2：需要搜索 + 计算
    print("\n" + "🔹" * 30)
    print("测试 2：人口密度计算（搜索 + 数据库 + 计算）")
    print("🔹" * 30)
    react_agent(
        "查询北京和纽约的人口与面积数据，分别计算人口密度，哪个城市更拥挤？"
    )

    # 测试问题 3：简单问题（可能只需一步）
    print("\n" + "🔹" * 30)
    print("测试 3：简单查询（可能只需一步）")
    print("🔹" * 30)
    react_agent(
        "上海今天天气怎么样？"
    )


if __name__ == "__main__":
    main()
