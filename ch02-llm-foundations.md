# 第 2 章：大模型基础能力

> 要建造一个能自主行动的 Agent，首先需要给它一颗足够强大的"大脑"。本章探讨大语言模型（LLM）作为 Agent 核心推理引擎时所具备的基础能力，以及如何通过 API 调用这些能力。

---

## 2.1 LLM 作为 Agent 的大脑

### 为什么 LLM 适合做推理引擎

传统软件需要开发者为每一种情况编写 `if-else` 逻辑。LLM 的出现改变了这一点——它可以处理模糊的、非结构化的输入，并产生合理的输出。这正是 Agent 所需要的：在不确定的环境中做出决策。

一个 Agent 在执行任务时，需要反复进行以下循环：

```mermaid
graph LR
    A[感知环境] --> B[理解意图]
    B --> C[制定计划]
    C --> D[选择工具]
    D --> E[执行动作]
    E --> F[观察结果]
    F --> A
```

LLM 承担了其中"理解意图"和"制定计划"这两个最困难的步骤。它不需要你穷举所有可能的情况——给它一段描述，它就能推理出下一步该做什么。

### LLM 的核心能力

作为 Agent 的大脑，LLM 提供了四项关键能力：

| 能力 | 说明 | Agent 场景示例 |
|------|------|---------------|
| **语言理解** | 准确理解用户的自然语言指令，包括隐含意图 | 用户说"帮我清理一下这个项目"，Agent 理解为删除临时文件、格式化代码等 |
| **指令跟随** | 严格遵循 System Prompt 中的行为规范 | 按照"只修改 src/ 目录下的文件"的约束执行 |
| **推理** | 多步逻辑推理，分解复杂任务 | 将"部署应用到生产环境"分解为构建、测试、推送、部署等步骤 |
| **代码生成** | 生成可执行的代码和命令 | 根据错误日志生成修复补丁 |

### 不同模型的能力与定位

以 Claude 系列为例，不同规格的模型适用于不同的 Agent 场景：

| 模型 | 特点 | 适用 Agent 场景 |
|------|------|----------------|
| **Claude Opus** | 最强推理能力，擅长复杂分析 | 代码架构设计、复杂 bug 调试、多步骤研究任务 |
| **Claude Sonnet** | 能力与速度的平衡 | 日常编码助手、文档生成、一般性任务 Agent |
| **Claude Haiku** | 极快响应，成本最低 | 意图分类、简单提取、高频调用的子任务 |

一个常见的架构模式是用 Haiku 做路由（判断用户意图），用 Sonnet 执行大部分任务，遇到难题时升级到 Opus。这种分层调度在控制成本的同时保证了质量。

---

## 2.2 上下文窗口

### 什么是上下文窗口

上下文窗口（Context Window）是 LLM 单次对话能"看到"的全部文本范围。你可以把它想象成模型的"工作记忆"——窗口内的信息模型可以利用，窗口外的信息对模型来说不存在。

对 Agent 来说，上下文窗口的大小直接决定了它能处理多复杂的任务。一个只有 4K token 上下文的模型很难同时理解一个大型代码文件和用户的修改需求；而 200K token 的上下文窗口则可以容纳大量信息。

### 200K token 能装下什么

Claude 的上下文窗口为 200K token。这个容量大约相当于：

| 内容类型 | 大约容量 |
|---------|---------|
| 英文文本 | ~150,000 词（约 500 页书） |
| 中文文本 | ~100,000 字 |
| Python 代码 | ~50,000 行 |
| 完整源文件 | 一个中型项目的全部核心代码 |

这意味着 Agent 可以在一次对话中同时加载项目的多个文件进行跨文件分析，这在以前是难以做到的。

### 上下文管理策略

虽然 200K token 很大，但在长时间运行的 Agent 中，上下文仍然会被填满。以下是三种常见的管理策略：

```mermaid
graph TD
    A[上下文即将耗尽] --> B{选择策略}
    B --> C[摘要压缩]
    B --> D[滑动窗口]
    B --> E[按需检索]
    C --> F[将历史对话压缩为摘要<br/>保留关键信息]
    D --> G[只保留最近 N 轮对话<br/>丢弃早期内容]
    E --> H[不预装信息<br/>需要时用工具检索]
```

**摘要压缩**：让 LLM 把之前的对话总结成几段话，然后用摘要替换原始内容。这样可以大幅缩减 token 用量，但会丢失细节。

**滑动窗口**：只保留最近的 N 轮对话。简单粗暴，适合任务之间关联性不强的场景。

**按需检索**（RAG 模式）：不把所有信息塞进上下文，而是给 Agent 一个"搜索"工具。需要什么信息就去检索什么信息。这是构建长期运行 Agent 的主流方案。

---

## 2.3 系统提示词（System Prompt）

### System Prompt 的作用

System Prompt 是你写给 LLM 的"角色说明书"。它在对话开始前设定，用户看不到，但模型会始终遵循。对于 Agent 来说，System Prompt 就是它的"操作手册"——定义了它是谁、能做什么、不能做什么、遇到问题怎么处理。

```mermaid
graph LR
    S[System Prompt<br/>定义角色和规则] --> M[模型行为]
    U[用户消息] --> M
    M --> R[模型响应]
```

### 设计 System Prompt 的原则

一个好的 Agent System Prompt 应该包含以下要素：

1. **角色定义**：明确告诉模型它是谁（"你是一个代码审查助手"）
2. **能力边界**：说明它能做什么、不能做什么
3. **行为规范**：输出格式、语气、处理异常的方式
4. **工具使用指导**：在什么情况下使用哪个工具
5. **安全约束**：不能执行的操作（如删除生产数据）

### 示例：代码审查 Agent 的 System Prompt

下面是一个实际可用的 System Prompt 设计：

```text
你是一个专业的代码审查助手。你的职责是审查用户提交的代码，找出问题并给出改进建议。

## 审查维度
- 正确性：逻辑错误、边界条件、空指针
- 安全性：SQL 注入、XSS、敏感信息泄露
- 性能：不必要的循环、内存泄漏、N+1 查询
- 可读性：命名规范、函数长度、注释质量

## 输出格式
对每个问题，使用以下格式：
- 🔴 严重 / 🟡 建议 / 🟢 优化
- 问题所在行号
- 问题描述
- 修复建议（附代码片段）

## 约束
- 只评论代码质量，不要修改业务逻辑
- 如果代码没有明显问题，直接说"代码质量良好"
- 不确定的问题用"建议确认"标注，而不是断言
```

关键在于**具体**。不要写"请认真审查代码"，而要明确列出审查的维度、输出的格式和行为的边界。模型遵循具体指令的能力远强于遵循模糊指令。

---

## 2.4 Tool Use / Function Calling

### 基本原理

LLM 本身只能生成文本，无法访问外部世界。Tool Use（工具调用）赋予了 LLM 操作外部系统的能力——查数据库、调用 API、读写文件、执行代码。

这是 Agent 区别于普通聊天机器人的核心机制。没有 Tool Use，LLM 只能"说"；有了 Tool Use，LLM 可以"做"。

交互流程如下：

```mermaid
sequenceDiagram
    participant U as 用户
    participant L as LLM
    participant T as 外部工具

    U->>L: 北京今天天气怎么样？
    Note over L: 我需要调用天气工具<br/>来获取实时数据
    L->>T: get_weather(city="北京")
    T-->>L: {"temp": 22, "condition": "晴"}
    Note over L: 拿到数据了，<br/>组织回复
    L->>U: 北京今天晴，气温 22°C，<br/>适合出行。
```

注意这里有两次 LLM 调用：第一次模型判断需要使用工具并生成工具调用请求；第二次模型拿到工具返回的结果后，生成最终的自然语言回复。这个"调用-执行-回传"的循环就是 Agent 执行任务的基本节奏。

### Claude 的 Tool Use 格式

在 Claude API 中，Tool Use 涉及三个关键概念：

**1. 工具定义（Tools Definition）**

在 API 请求中通过 `tools` 参数声明可用工具，每个工具用 JSON Schema 描述其参数：

```python
tools = [
    {
        "name": "get_weather",
        "description": "获取指定城市的当前天气信息",
        "input_schema": {
            "type": "object",
            "properties": {
                "city": {
                    "type": "string",
                    "description": "城市名称，如'北京'、'上海'"
                }
            },
            "required": ["city"]
        }
    }
]
```

`description` 字段非常重要——模型依据它来判断何时使用这个工具。描述不清晰会导致模型在不该用的时候用、该用的时候不用。

**2. 工具调用（tool_use content block）**

当模型决定使用工具时，返回的 `content` 中会包含一个 `type: "tool_use"` 的块：

```json
{
    "type": "tool_use",
    "id": "toolu_01A09q90qw90lq917835lq",
    "name": "get_weather",
    "input": {"city": "北京"}
}
```

注意 `stop_reason` 会是 `"tool_use"` 而不是 `"end_turn"`，这是你判断模型是否请求工具调用的信号。

**3. 工具结果（tool_result）**

你执行完工具后，需要把结果以 `tool_result` 消息回传给模型：

```json
{
    "role": "user",
    "content": [
        {
            "type": "tool_result",
            "tool_use_id": "toolu_01A09q90qw90lq917835lq",
            "content": "北京，晴，22°C，湿度 45%"
        }
    ]
}
```

`tool_use_id` 必须与之前的 `tool_use` 块中的 `id` 匹配，这样模型才能将结果与请求对应起来。

### JSON Schema 定义工具参数

JSON Schema 是描述工具输入参数的标准方式。以下是常用的类型定义：

```json
{
    "type": "object",
    "properties": {
        "query":    {"type": "string",  "description": "搜索关键词"},
        "limit":    {"type": "integer", "description": "返回结果数量", "default": 10},
        "verbose":  {"type": "boolean", "description": "是否返回详细信息"},
        "tags":     {"type": "array",   "items": {"type": "string"}, "description": "过滤标签"},
        "priority": {"type": "string",  "enum": ["low", "medium", "high"], "description": "优先级"}
    },
    "required": ["query"]
}
```

好的 Schema 设计有几个要点：

- 每个字段都写 `description`，这是模型理解参数含义的依据
- 用 `required` 明确哪些参数是必填的
- 用 `enum` 限制取值范围，避免模型生成无效值
- 参数名用英文（模型处理更稳定），描述用中文

---

## 2.5 实践：最小 Tool Use 示例

理论讲完了，让我们写一个完整可运行的示例。这个脚本定义了一个 `get_weather` 工具，让 Claude 在需要时调用它，然后把结果返回给模型生成最终回复。

完整代码见 `code/ch02/tool_use_demo.py`，核心流程如下：

```python
import anthropic

client = anthropic.Anthropic()

# 第一步：定义工具
tools = [
    {
        "name": "get_weather",
        "description": "获取指定城市的当前天气信息",
        "input_schema": {
            "type": "object",
            "properties": {
                "city": {
                    "type": "string",
                    "description": "城市名称"
                }
            },
            "required": ["city"]
        }
    }
]

# 第二步：发送请求，附带工具定义
response = client.messages.create(
    model="claude-sonnet-4-20250514",
    max_tokens=1024,
    tools=tools,
    messages=[{"role": "user", "content": "北京今天天气怎么样？"}]
)

# 第三步：检查是否有 tool_use，如果有则执行工具并回传结果
# （完整处理逻辑见 code/ch02/tool_use_demo.py）
```

运行效果：

```text
$ python tool_use_demo.py
用户: 北京今天天气怎么样？
模型请求调用工具: get_weather(city=北京)
工具返回: 北京，晴，22°C，湿度 45%，西北风 3 级
最终回复: 北京今天天气不错，晴天，气温 22 摄氏度，湿度 45%，有西北风 3 级，适合外出活动。
```

这个看似简单的脚本，已经包含了 Agent 的核心模式：**感知（接收用户输入）→ 推理（判断需要工具）→ 行动（调用工具）→ 综合（生成回复）**。后续章节中构建的复杂 Agent，本质上只是在这个循环中加入更多的工具和更复杂的调度逻辑。

---

## 2.6 Extended Thinking

### 什么是 Extended Thinking

Extended Thinking（扩展思考）是 Claude 的一项高级能力。启用后，模型会在生成最终回复之前进行一段更深入的内部推理——类似人类在回答复杂问题前先在草稿纸上演算一番。

普通模式下，模型直接从输入生成输出；Extended Thinking 模式下，模型先输出一段思考过程（thinking block），然后再给出结论。

```mermaid
graph LR
    subgraph 普通模式
        I1[输入] --> O1[输出]
    end
    subgraph Extended Thinking 模式
        I2[输入] --> T[深度思考<br/>分析推理链] --> O2[输出]
    end
```

### 何时使用

Extended Thinking 并非总是必要的，它在以下场景中效果显著：

| 场景 | 示例 |
|------|------|
| **复杂推理** | 多步逻辑推导、策略规划 |
| **数学计算** | 多步数学证明、统计分析 |
| **代码分析** | 理解大型代码库、定位复杂 bug |
| **权衡决策** | 需要考虑多个因素的方案选择 |

对于 Agent 而言，Extended Thinking 特别适合用在"规划"阶段——让模型花更多时间思考任务的分解方案，而不是匆忙开始执行。

### API 调用方式

启用 Extended Thinking 只需在请求中添加 `thinking` 参数：

```python
response = client.messages.create(
    model="claude-sonnet-4-20250514",
    max_tokens=16000,
    thinking={
        "type": "enabled",
        "budget_tokens": 10000  # 分配给思考过程的 token 预算
    },
    messages=[{"role": "user", "content": "分析这段代码的性能瓶颈..."}]
)
```

`budget_tokens` 控制模型可以用多少 token 来"思考"。值越大，模型思考得越深入，但也越慢、越贵。一般建议：

- 简单任务：不启用（省时省钱）
- 中等任务：`budget_tokens=5000`
- 复杂任务：`budget_tokens=10000` 或更多

响应中会包含一个 `thinking` 类型的 content block：

```python
for block in response.content:
    if block.type == "thinking":
        print(f"思考过程: {block.thinking}")
    elif block.type == "text":
        print(f"最终回复: {block.text}")
```

完整的 Extended Thinking 示例见 `code/ch02/extended_thinking_demo.py`。

> **注意**：启用 Extended Thinking 时不能同时设置 `temperature` 参数（模型固定使用 temperature=1），也不能使用 `system` 参数中的某些缓存功能。详细限制请参阅 Anthropic 官方文档。

---

## 2.7 小结

本章介绍了大语言模型作为 Agent 核心引擎的基础能力。让我们回顾关键要点：

```mermaid
mindmap
  root((LLM 基础能力))
    核心能力
      语言理解
      指令跟随
      推理
      代码生成
    上下文窗口
      200K token
      摘要压缩
      滑动窗口
      按需检索
    System Prompt
      角色定义
      能力边界
      行为规范
    Tool Use
      工具定义
      工具调用
      结果回传
    Extended Thinking
      深度推理
      预算控制
```

这些能力单独看并不复杂，但组合起来就构成了 Agent 的基础运行时。下一章我们将进入 Agent 的核心架构模式——ReAct 循环，看看如何把这些基础能力编排成一个能自主完成任务的系统。

---

**本章配套代码：**

| 文件 | 说明 |
|------|------|
| `code/ch02/tool_use_demo.py` | 最小 Tool Use 完整示例 |
| `code/ch02/extended_thinking_demo.py` | Extended Thinking 示例 |
