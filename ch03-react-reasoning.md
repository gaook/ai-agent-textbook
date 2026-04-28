# 第 3 章：ReAct 与推理框架

> **贯穿示例**：假设用户问了一个看似简单的问题——"北京今天的气温是多少摄氏度？换算成华氏度后，比纽约高还是低？"。要回答这个问题，Agent 需要搜索北京天气、搜索纽约天气、做单位换算、最后比较并给出结论。我们将用这个例子贯穿全章，逐步展示不同推理框架如何处理它。

---

## 3.1 从单轮问答到多步推理

### 单轮 Tool Use 的局限

在第 2 章中，我们学会了让 LLM 调用工具：模型输出一个工具调用请求，我们执行后把结果返回给模型，模型据此生成最终回答。这个"请求→执行→回答"的流程只有**一轮**工具调用，适合一步就能解决的问题，比如"今天北京天气如何？"——调一次天气 API 就够了。

但面对我们的贯穿示例，单轮调用就力不从心了：

| 步骤 | 需要做的事 | 依赖 |
|------|-----------|------|
| 1 | 搜索北京当前气温 | 无 |
| 2 | 搜索纽约当前气温 | 无 |
| 3 | 将摄氏度换算为华氏度 | 依赖步骤 1 的结果 |
| 4 | 比较两个温度并回答 | 依赖步骤 2、3 的结果 |

这里至少需要 **两次搜索 + 一次计算**，而且后续步骤依赖前面的结果。单轮 Tool Use 无法完成这种**多步骤、有依赖关系**的任务。

### 多步推理的必要性

解决方案很直观：让 Agent 进入一个**循环**——每一轮都可以思考、调用工具、观察结果，然后决定下一步做什么，直到它认为可以给出最终答案为止。这就是多步推理的核心思想，也是本章要深入探讨的内容。

---

## 3.2 ReAct：推理与行动的交织

### 核心思想

ReAct（**Re**asoning + **Act**ing）由 Yao et al. 在 2022 年提出，是当前大多数 Agent 框架的理论基础。它的核心洞察是：

> **推理（Reasoning）和行动（Acting）应该交替进行，而不是分开处理。**

人类解决复杂问题时，不会先把所有事情想清楚再动手，也不会不加思考就蛮干。我们是一边想一边做——看到中间结果后调整计划。ReAct 让 LLM 也具备了这种能力。

### Thought → Action → Observation 循环

ReAct 的核心是一个三步循环：

```mermaid
flowchart TD
    A[用户提问] --> B{Agent 循环}
    B --> C["🧠 Thought\n（思考下一步该做什么）"]
    C --> D["🔧 Action\n（调用工具执行操作）"]
    D --> E["👁 Observation\n（观察工具返回结果）"]
    E --> F{是否能给出最终回答？}
    F -- 否 --> C
    F -- 是 --> G[生成最终回答]

    style C fill:#e1f5fe
    style D fill:#fff3e0
    style E fill:#e8f5e9
    style G fill:#f3e5f5
```

用我们的贯穿示例来走一遍这个循环：

**第 1 轮：**
- **Thought**：用户想比较北京和纽约的气温。我需要先查北京的天气。
- **Action**：调用 `search("北京 当前气温")`
- **Observation**：北京当前气温 22°C

**第 2 轮：**
- **Thought**：已经知道北京是 22°C。接下来需要查纽约的气温。
- **Action**：调用 `search("纽约 当前气温")`
- **Observation**：纽约当前气温 65°F

**第 3 轮：**
- **Thought**：北京 22°C，纽约 65°F。需要统一单位。先把 22°C 换算成华氏度。
- **Action**：调用 `calculate("22 * 9/5 + 32")`
- **Observation**：71.6

**第 4 轮：**
- **Thought**：北京 22°C = 71.6°F，纽约 65°F。71.6 > 65，所以北京更热。现在可以回答了。
- **最终回答**：北京今天气温 22°C（71.6°F），纽约 65°F。北京比纽约高约 6.6°F。

### ReAct vs 纯 CoT vs 纯 Action

为什么不能只用推理或只用行动？下表做了对比：

| 维度 | 纯 CoT（只推理） | 纯 Action（只行动） | ReAct（推理+行动） |
|------|-----------------|-------------------|-------------------|
| 工作方式 | 模型在内部推理，不调用任何工具 | 模型直接调用工具，不输出推理过程 | 交替进行推理和工具调用 |
| 信息来源 | 仅依赖模型内部知识 | 依赖外部工具，但缺乏规划 | 内部推理 + 外部工具 |
| 可解释性 | 高（能看到推理链） | 低（只能看到工具调用序列） | 高（每步都有思考说明） |
| 错误恢复 | 差（一旦推理走偏无法纠正） | 差（盲目执行，不反思结果） | 好（观察结果后可调整策略） |
| 适用场景 | 纯逻辑推理、数学证明 | 简单的信息检索 | 需要多步骤、多工具协作的复杂任务 |
| 典型问题 | 事实性错误（幻觉） | 冗余调用、死循环 | 兼顾准确性与效率 |

ReAct 的优势在于：**Thought 环节让模型有机会规划和反思，Action 环节让模型获取真实信息，两者交织形成了一个自我修正的闭环。**

---

## 3.3 Chain-of-Thought 提示

Chain-of-Thought（CoT）是 ReAct 中"Thought"部分的理论基础。理解 CoT 有助于我们设计更好的 Agent 提示词。

### 原理：让模型展示思考过程

Wei et al.（2022）发现，当模型被要求**逐步展示推理过程**时，回答复杂问题的准确率会大幅提升。这是因为 LLM 本质上是"下一个 token 预测器"——当它生成中间推理步骤时，这些步骤会成为后续推理的上下文，相当于给模型提供了"草稿纸"。

### Zero-shot CoT

最简单的方式是在提示词末尾加一句话：

```
问题：一个商店有 5 箱苹果，每箱 12 个。卖出 23 个后还剩多少？
请一步一步思考。
```

仅仅加上"请一步一步思考"，模型就会输出中间步骤：

> 1. 总共有 5 × 12 = 60 个苹果
> 2. 卖出 23 个
> 3. 剩余 60 - 23 = 37 个

这就是 **Zero-shot CoT**——不需要提供示例，只需一句指令就能激活推理能力。

### Few-shot CoT

对于更复杂的任务，我们可以在提示词中提供**带推理过程的示例**：

```
示例：
问：小明有 3 个红球和 5 个蓝球，他给了小红 2 个红球，又买了 4 个蓝球。现在各有多少？
思考：
- 红球：3 - 2 = 1 个
- 蓝球：5 + 4 = 9 个
答：红球 1 个，蓝球 9 个。

现在回答：
问：...
```

Few-shot CoT 通过示例"教"模型如何组织推理过程，对于特定领域的任务特别有效。

### CoT 在 Agent 中的应用

在 ReAct 框架中，CoT 不是作为独立的提示技巧使用，而是融入到每一轮的 Thought 环节中。Agent 的系统提示词会包含类似这样的指令：

```
在每次调用工具之前，先用 <thinking> 标签说明你的推理过程：
- 你目前掌握了哪些信息
- 你还需要什么信息
- 下一步应该做什么，为什么
```

---

## 3.4 反思与自我纠错（Reflection）

### 当 ReAct 循环出错

ReAct 循环并不完美。模型可能在某一步选错了工具、误解了观察结果、或者陷入了重复调用的死循环。这时候需要一种更高层次的机制——**反思（Reflection）**。

### Reflexion 框架

Shinn et al.（2023）提出的 Reflexion 框架在 ReAct 的基础上增加了一个**反思层**：

```mermaid
flowchart TD
    A[任务] --> B[ReAct 循环执行]
    B --> C{任务完成？}
    C -- 成功 --> D[返回结果]
    C -- 失败 --> E["🪞 反思\n分析失败原因"]
    E --> F["📝 经验总结\n记录教训"]
    F --> G["♻️ 重试\n带着经验重新执行"]
    G --> B

    style E fill:#ffebee
    style F fill:#fff8e1
    style G fill:#e8f5e9
```

反思的三个步骤：

1. **自我评估**：Agent 检查自己的输出是否正确、是否完整。例如，发现搜索结果是过期数据，或者计算结果不合理。
2. **总结经验**：将失败原因提炼为一条简短的教训。例如，"搜索天气时应该指定日期，否则可能得到预报而非实况"。
3. **改进策略**：在下一次尝试中，将经验作为额外上下文提供给模型，避免重蹈覆辙。

### 在 Agent 循环中加入反思

在实际实现中，反思可以嵌入到 ReAct 循环内部，而不需要等任务完全失败才触发。一种常见做法是设置**检查点**：

```python
# 伪代码：带反思的 Agent 循环
for step in range(max_steps):
    thought = model.think(context)
    action, result = model.act(thought)
    context.append(result)

    # 每 N 步做一次反思
    if step % 3 == 0 and step > 0:
        reflection = model.reflect(context)
        # "到目前为止进展是否顺利？有没有走偏？"
        context.append(reflection)
```

这种"边走边反思"的模式显著提升了 Agent 处理长任务的成功率。

---

## 3.5 Extended Thinking 与推理

### 什么是 Extended Thinking

Claude 提供了一个强大的能力——**Extended Thinking**（扩展思考）。开启后，模型会在生成回答之前先进行一段内部推理过程，这段推理以 `thinking` 内容块的形式返回。

与普通的 CoT 提示不同，Extended Thinking 是模型**原生支持**的深度思考模式。模型会自主决定如何分解问题、考虑哪些边界情况、以及如何组织最终回答。

### Thinking Token 的作用

当 Extended Thinking 开启时，API 返回的消息中会包含 `thinking` 类型的内容块：

```python
response = client.messages.create(
    model="claude-sonnet-4-20250514",
    max_tokens=8000,
    thinking={
        "type": "enabled",
        "budget_tokens": 5000  # 分配给思考的 token 预算
    },
    messages=[{"role": "user", "content": "..."}]
)

for block in response.content:
    if block.type == "thinking":
        print("模型的内部思考：", block.thinking)
    elif block.type == "text":
        print("最终回答：", block.text)
```

`thinking` 块中包含的是模型的内部推理过程——它如何分析问题、权衡不同方案、处理边界情况。这些推理过程对最终回答的质量有直接影响。

### 何时开启 Extended Thinking

| 场景 | 是否推荐 | 原因 |
|------|---------|------|
| 复杂的多步骤规划 | 推荐 | 模型需要仔细规划执行顺序 |
| 涉及多工具协调 | 推荐 | 需要推理工具之间的依赖关系 |
| 简单的信息检索 | 不推荐 | 不需要深度思考，浪费 token |
| 需要快速响应 | 不推荐 | 思考过程增加延迟 |
| 代码生成与调试 | 推荐 | 帮助模型理清逻辑、考虑边界情况 |

在 Agent 场景中，Extended Thinking 特别适合用在**规划阶段**——比如 Agent 刚收到一个复杂任务时，让它先深入思考执行计划，然后再进入 ReAct 循环逐步执行。

---

## 3.6 实践：手写一个 ReAct Agent

现在让我们把理论付诸实践。下面我们用 Python + Anthropic SDK 实现一个完整的 ReAct Agent，它能回答我们的贯穿示例。

### 工具定义

我们定义三个工具：

1. **search** — 模拟搜索引擎，查询实时信息
2. **calculate** — 数学计算器，执行算术运算
3. **query_database** — 模拟数据库查询，获取结构化数据

### 完整代码

完整可运行的代码见 `code/ch03/react_agent.py`。这里展示核心结构：

```python
import anthropic
import json

client = anthropic.Anthropic()

# ── 工具定义（告诉模型有哪些工具可用）──────────────────────────
tools = [
    {
        "name": "search",
        "description": "搜索引擎，用于查询实时信息，如天气、新闻、百科知识等。",
        "input_schema": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "搜索关键词"
                }
            },
            "required": ["query"]
        }
    },
    # ... calculate, query_database 类似
]

# ── 工具执行函数 ──────────────────────────────────────────────
def execute_tool(name: str, input_data: dict) -> str:
    """根据工具名称执行对应的操作，返回结果字符串。"""
    if name == "search":
        # 这里用模拟数据；实际项目中接入真实 API
        return mock_search(input_data["query"])
    elif name == "calculate":
        return str(eval(input_data["expression"]))  # 仅用于演示
    elif name == "query_database":
        return mock_query(input_data["sql"])

# ── ReAct 核心循环 ────────────────────────────────────────────
def react_agent(user_question: str, max_turns: int = 10) -> str:
    """
    ReAct Agent 主循环。
    发送消息 → 检查 tool_use → 执行工具 → 追加 tool_result → 继续，
    直到模型返回纯文本回答。
    """
    messages = [{"role": "user", "content": user_question}]
    system_prompt = (
        "你是一个善于多步推理的助手。在调用工具之前，"
        "先简要说明你的思考过程和下一步计划。"
    )

    for turn in range(max_turns):
        response = client.messages.create(
            model="claude-sonnet-4-20250514",
            max_tokens=4096,
            system=system_prompt,
            tools=tools,
            messages=messages,
        )

        # 如果模型决定结束对话（stop_reason 不是 tool_use）
        if response.stop_reason == "end_turn":
            # 提取最终文本回答
            return extract_text(response)

        # 处理模型返回的每个内容块
        assistant_content = response.content
        messages.append({"role": "assistant", "content": assistant_content})

        # 收集所有工具调用的结果
        tool_results = []
        for block in assistant_content:
            if block.type == "tool_use":
                print(f"  🔧 调用工具: {block.name}({block.input})")
                result = execute_tool(block.name, block.input)
                print(f"  📎 结果: {result}")
                tool_results.append({
                    "type": "tool_result",
                    "tool_use_id": block.id,
                    "content": result,
                })

        # 将工具结果追加到消息历史
        messages.append({"role": "user", "content": tool_results})

    return "达到最大轮次限制，未能完成任务。"
```

上面的代码展示了 ReAct 循环的骨架。注意几个关键点：

1. **系统提示词**要求模型在调用工具前先说明思考过程——这就是 ReAct 中的 Thought
2. **`stop_reason`** 是判断循环是否结束的关键：`"end_turn"` 表示模型认为可以给出最终答案，`"tool_use"` 表示模型需要调用工具
3. **消息历史**不断累积，每一轮的 Thought、Action、Observation 都保留在上下文中，供后续推理使用

### 运行效果

当我们运行 `react_agent("北京今天的气温是多少摄氏度？换算成华氏度后，比纽约高还是低？")` 时，输出如下：

```
==================================================
用户提问: 北京今天的气温是多少摄氏度？换算成华氏度后，比纽约高还是低？
==================================================

── 第 1 轮 ──────────────────────────────────────
  💭 思考: 我需要分别查询北京和纽约的气温，然后进行换算和比较。先查北京。
  🔧 调用工具: search({"query": "北京 今天 气温"})
  📎 结果: 北京今日天气：晴，当前气温 22°C，体感温度 20°C ...

── 第 2 轮 ──────────────────────────────────────
  💭 思考: 北京气温 22°C。接下来查纽约的气温。
  🔧 调用工具: search({"query": "纽约 今天 气温"})
  📎 结果: 纽约今日天气：多云，当前气温 65°F (18.3°C) ...

── 第 3 轮 ──────────────────────────────────────
  💭 思考: 北京 22°C，纽约 65°F。我需要将 22°C 换算为华氏度来比较。
  🔧 调用工具: calculate({"expression": "22 * 9 / 5 + 32"})
  📎 结果: 71.6

── 最终回答 ──────────────────────────────────────
北京今天气温 22°C，换算成华氏度为 71.6°F。
纽约今天气温 65°F。
北京比纽约高约 6.6°F（约 3.7°C）。
```

完整的可运行代码（包含模拟工具数据、详细注释、以及多个测试问题）请见：

```
code/ch03/react_agent.py
```

---

## 3.7 小结

本章从单轮问答的局限出发，逐步介绍了构建智能 Agent 所需的推理框架：

```mermaid
flowchart LR
    A["单轮 Tool Use\n（第2章）"] --> B["ReAct\n推理+行动循环"]
    B --> C["CoT\n链式思考"]
    B --> D["Reflection\n反思纠错"]
    B --> E["Extended Thinking\n深度推理"]

    style A fill:#e0e0e0
    style B fill:#bbdefb
    style C fill:#c8e6c9
    style D fill:#ffe0b2
    style E fill:#e1bee7
```

**核心要点回顾：**

1. **ReAct 是 Agent 的核心范式**。Thought → Action → Observation 的循环让 LLM 能够处理需要多步骤、多工具协作的复杂任务。当前主流 Agent 框架（LangChain、LlamaIndex、AutoGen 等）的底层都是 ReAct 模式。

2. **Chain-of-Thought 增强推理质量**。无论是 Zero-shot 的"请一步一步思考"，还是 Few-shot 的示例引导，CoT 都能显著提升模型在复杂问题上的表现。在 Agent 的系统提示词中融入 CoT 要求，是一个低成本高回报的优化。

3. **反思机制提升鲁棒性**。通过在循环中加入自我评估和经验总结，Agent 能够从错误中恢复，避免陷入重复失败的死循环。

4. **Extended Thinking 适合规划阶段**。对于需要深度分析的复杂任务，开启 Claude 的 Extended Thinking 能显著提升 Agent 的规划质量。

5. **Claude 的 Tool Use 天然支持 ReAct**。Claude 的 API 设计——`tool_use` 停止原因、结构化的工具调用与结果返回——天然适配 ReAct 循环。正如 3.6 节的代码所示，只需不到 100 行 Python 代码就能实现一个功能完整的 ReAct Agent。

在下一章中，我们将深入**工具使用（Tool Use）**的设计与实践——工具描述的艺术、错误处理、多工具协作，让 Agent 的"双手"更加灵巧。
