"""
第 2 章配套代码：Extended Thinking 示例

演示 Claude 的 Extended Thinking（扩展思考）功能：
- 启用深度思考模式，让模型在回答前进行更充分的推理
- 展示如何设置 thinking 预算
- 展示如何从响应中分别提取思考过程和最终回复

运行前准备：
    pip install anthropic
    export ANTHROPIC_API_KEY="你的API密钥"

运行：
    python extended_thinking_demo.py
"""

import anthropic


def demo_extended_thinking():
    """演示 Extended Thinking 的基本用法。"""

    client = anthropic.Anthropic()

    # 一个需要深度思考的问题——代码性能分析
    user_message = """
请分析以下 Python 代码的性能问题，并给出优化建议：

```python
def find_duplicates(lst):
    duplicates = []
    for i in range(len(lst)):
        for j in range(i + 1, len(lst)):
            if lst[i] == lst[j] and lst[i] not in duplicates:
                duplicates.append(lst[i])
    return duplicates

def process_data(records):
    result = {}
    for record in records:
        key = record['category']
        if key not in result:
            result[key] = []
        result[key].append(record)

    sorted_result = {}
    for key in sorted(result.keys()):
        sorted_result[key] = sorted(result[key],
                                     key=lambda x: x['timestamp'])
    return sorted_result
```
"""

    print("用户问题: 分析代码性能问题并给出优化建议")
    print("=" * 60)

    # 启用 Extended Thinking
    # budget_tokens 控制模型思考过程的最大 token 数
    response = client.messages.create(
        model="claude-sonnet-4-20250514",
        max_tokens=16000,
        thinking={
            "type": "enabled",
            "budget_tokens": 8000,  # 为思考过程分配 8000 token 预算
        },
        messages=[
            {"role": "user", "content": user_message}
        ],
    )

    # 遍历响应内容块，分别处理思考过程和最终回复
    for block in response.content:
        if block.type == "thinking":
            # thinking 块包含模型的内部推理过程
            print("\n【思考过程】")
            print("-" * 40)
            # 只打印前 500 字符作为预览（完整内容可能很长）
            thinking_text = block.thinking
            if len(thinking_text) > 500:
                print(thinking_text[:500])
                print(f"\n... (思考过程共 {len(thinking_text)} 字符，已截断)")
            else:
                print(thinking_text)
            print("-" * 40)

        elif block.type == "text":
            # text 块包含最终的回复
            print("\n【最终回复】")
            print(block.text)

    # 打印 token 使用统计
    print("\n" + "=" * 60)
    print("Token 使用统计:")
    print(f"  输入 token: {response.usage.input_tokens}")
    print(f"  输出 token: {response.usage.output_tokens}")


def demo_thinking_vs_normal():
    """对比普通模式和 Extended Thinking 模式的回答质量。"""

    client = anthropic.Anthropic()

    # 一个需要仔细推理的逻辑题
    question = "一个房间里有 100 个人。99% 的人离开了房间。要使剩下的人占房间里总人数的 2%，还需要多少人离开？"

    print(f"问题: {question}")
    print("=" * 60)

    # --- 普通模式 ---
    print("\n【普通模式】")
    normal_response = client.messages.create(
        model="claude-sonnet-4-20250514",
        max_tokens=1024,
        messages=[{"role": "user", "content": question}],
    )
    for block in normal_response.content:
        if hasattr(block, "text"):
            print(block.text)

    # --- Extended Thinking 模式 ---
    print("\n【Extended Thinking 模式】")
    thinking_response = client.messages.create(
        model="claude-sonnet-4-20250514",
        max_tokens=8000,
        thinking={
            "type": "enabled",
            "budget_tokens": 5000,
        },
        messages=[{"role": "user", "content": question}],
    )
    for block in thinking_response.content:
        if block.type == "thinking":
            print(f"(思考了 {len(block.thinking)} 字符)")
        elif block.type == "text":
            print(block.text)


if __name__ == "__main__":
    print("=== 演示 1: Extended Thinking 基本用法 ===\n")
    demo_extended_thinking()

    print("\n\n=== 演示 2: 普通模式 vs Extended Thinking 对比 ===\n")
    demo_thinking_vs_normal()
