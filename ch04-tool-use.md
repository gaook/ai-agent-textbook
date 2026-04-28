# 第 4 章：工具使用（Tool Use）

> "语言模型的边界，不在于它知道什么，而在于它能做什么。"

前几章我们了解了 Agent 的基本架构和 ReAct 推理框架。但仅靠文本生成，Agent 只是一个"嘴上功夫"的助手——它可以侃侃而谈，却无法查询实时数据、执行计算、操作外部系统。**工具使用**（Tool Use）是让 Agent 从"能说"变为"能做"的关键一步。

本章将系统讲解工具使用的设计、实现与最佳实践，并在最后构建一个完整的多工具 Agent。

---

## 4.1 工具是 Agent 的双手

### 4.1.1 为什么需要工具

大语言模型（LLM）本质上是一个文本到文本的函数。它的能力边界非常明确：

| 能力 | 无工具 | 有工具 |
|------|--------|--------|
| 回答常识问题 | ✅ | ✅ |
| 查询实时天气 | ❌ | ✅ |
| 精确数学计算 | ❌（常出错） | ✅ |
| 读写数据库 | ❌ | ✅ |
| 发送邮件/消息 | ❌ | ✅ |
| 调用外部 API | ❌ | ✅ |

没有工具的 LLM 就像一个博学但被关在房间里的顾问——知识渊博，但无法触及房间外的任何东西。工具就是打开房门的钥匙。

### 4.1.2 工具的分类

在实际开发中，工具大致可分为三类：

```mermaid
graph LR
    A[Agent 工具] --> B[信息获取类]
    A --> C[操作执行类]
    A --> D[计算类]
    B --> B1[搜索引擎]
    B --> B2[数据库查询]
    B --> B3[API 调用]
    C --> C1[发送消息]
    C --> C2[文件读写]
    C --> C3[系统命令]
    D --> D1[数学计算]
    D --> D2[数据分析]
    D --> D3[代码执行]
```

- **信息获取类**：从外部世界获取信息，如查天气、搜索网页、读取文件。这类工具是"只读"的，风险较低。
- **操作执行类**：对外部世界产生副作用，如发邮件、写数据库、调用支付接口。这类工具需要格外注意安全性。
- **计算类**：利用外部计算能力弥补 LLM 的短板，如精确算术、代码执行、数据统计。

理解这三类工具的区别很重要——它直接影响你的安全策略和错误处理方式。

---

## 4.2 工具描述的艺术

工具描述是 Agent 系统中最容易被低估的环节。模型完全依赖工具描述来决定**何时调用**某个工具、**传入什么参数**。一个含糊的描述会导致模型频繁误用工具；一个精确的描述则能让模型如臂使指。

### 4.2.1 JSON Schema 定义工具

当前主流 LLM API（OpenAI、Anthropic、Google 等）都采用 JSON Schema 来定义工具。一个完整的工具定义包含三部分：

```json
{
  "name": "get_weather",
  "description": "查询指定城市的当前天气信息，包括气温、湿度和天气状况。",
  "input_schema": {
    "type": "object",
    "properties": {
      "city": {
        "type": "string",
        "description": "城市名称，例如 '北京'、'上海'"
      },
      "unit": {
        "type": "string",
        "enum": ["celsius", "fahrenheit"],
        "description": "温度单位，默认为 celsius"
      }
    },
    "required": ["city"]
  }
}
```

三个关键字段各有用途：
- **`name`**：工具的唯一标识，模型通过它来"点名"调用。
- **`description`**：告诉模型这个工具**做什么**以及**什么时候该用它**。
- **`input_schema`**：告诉模型需要提供哪些参数，以及参数的类型和约束（Anthropic API 使用 `input_schema`，注意与 OpenAI 的 `parameters` 字段区分）。

### 4.2.2 好描述 vs 差描述

工具描述的质量直接决定模型的调用准确率。来看一组对比：

**差的描述：**

```json
{
  "name": "search",
  "description": "搜索",
  "parameters": {
    "type": "object",
    "properties": {
      "q": { "type": "string" }
    }
  }
}
```

问题在哪？`description` 只有一个字"搜索"——搜索什么？网页？数据库？本地文件？模型无从判断。参数名 `q` 也过于简略，模型不确定该传入什么格式的内容。

**好的描述：**

```json
{
  "name": "search_knowledge_base",
  "description": "在内部知识库中搜索相关文档。当用户提出关于公司产品、政策或技术文档的问题时，使用此工具检索相关信息。返回最相关的前 5 条结果。",
  "parameters": {
    "type": "object",
    "properties": {
      "query": {
        "type": "string",
        "description": "搜索查询语句，应为自然语言短语，例如 '退货政策' 或 '产品保修期限'"
      },
      "category": {
        "type": "string",
        "enum": ["product", "policy", "technical"],
        "description": "限定搜索的文档类别，不确定时可省略"
      }
    },
    "required": ["query"]
  }
}
```

### 4.2.3 工具描述最佳实践

总结为四条原则：

1. **`description` 要说明"何时使用"**：不只描述功能，还要告诉模型在什么场景下应该选择这个工具。例如"当用户询问实时天气时使用此工具"比"查询天气"好得多。

2. **参数类型要精确**：用 `integer` 而非 `string` 表示数量；用 `enum` 限定有限取值范围；用 `required` 标注必填参数。类型越精确，模型出错越少。

3. **用 `enum` 约束取值**：如果一个参数只有几种合法取值，务必用 `enum` 列出。这比在 `description` 里写"取值范围为 A、B、C"更可靠。

4. **参数的 `description` 要补充语义**：参数名往往不够自解释，用 `description` 补充说明参数的含义、格式要求和示例值。

---

## 4.3 工具执行与错误处理

模型决定调用工具后，**执行**的责任在我们的代码上。这个环节需要考虑健壮性和安全性。

### 4.3.1 异常处理

工具执行可能遇到各种异常：网络超时、参数不合法、权限不足、第三方服务宕机……关键原则是：**永远不要让异常静默失败，要将错误信息反馈给模型**。

```python
def execute_tool(tool_name: str, arguments: dict) -> str:
    """执行工具并返回结果字符串。出错时返回错误描述而非抛异常。"""
    try:
        if tool_name == "get_weather":
            return get_weather(**arguments)
        elif tool_name == "calculate":
            return calculate(**arguments)
        else:
            return f"错误：未知工具 '{tool_name}'"
    except TypeError as e:
        return f"参数错误：{e}"
    except TimeoutError:
        return "错误：工具执行超时，请稍后重试"
    except Exception as e:
        return f"工具执行失败：{type(e).__name__}: {e}"
```

为什么要返回错误信息而非抛异常？因为模型拿到错误信息后，往往能自我纠正——比如换一个参数值重试、改用其他工具、或者直接告诉用户当前无法完成。这就是 Agent 的自适应能力。

### 4.3.2 安全考量

操作执行类工具尤其需要安全防护：

- **输入验证**：永远不要信任模型传入的参数。模型可能生成恶意输入（尤其在用户提示注入的场景下）。例如 `calculate` 工具绝不能直接使用 Python 的 `eval()`，而应使用安全的表达式求值库。
- **权限控制**：区分读操作和写操作。读操作可以较宽松；写操作（如删除文件、发送邮件）需要二次确认或白名单机制。
- **速率限制**：防止模型陷入死循环反复调用工具，应设置单次对话的最大工具调用次数。

### 4.3.3 重试策略

并非所有错误都应立即放弃。一个合理的重试策略如下：

```mermaid
flowchart TD
    A[调用工具] --> B{执行成功?}
    B -->|是| C[返回结果给模型]
    B -->|否| D{错误类型?}
    D -->|参数错误| E[返回错误信息给模型<br/>让模型修正参数]
    D -->|暂时性错误<br/>网络超时等| F{重试次数 < 上限?}
    F -->|是| G[等待后重试]
    G --> A
    F -->|否| H[返回超时错误给模型]
    D -->|永久性错误<br/>权限不足等| I[返回错误信息给模型]
```

注意两个要点：
- **参数错误不要自动重试**，而是交回给模型处理——模型比我们更懂用户意图，它能智能地调整参数。
- **暂时性错误（网络抖动等）可以自动重试**，但要设置上限和退避间隔。

---

## 4.4 多工具协作

真实场景中，完成一个用户请求往往需要调用多个工具。模型需要自行规划调用顺序，处理工具间的数据依赖。

### 4.4.1 并行调用与串行调用

现代 LLM API 支持模型在单次回复中请求调用多个工具。这带来两种执行模式：

- **并行调用**：多个工具之间没有数据依赖，可以同时执行。例如同时查询北京和上海的天气。
- **串行调用**：后一个工具依赖前一个工具的结果。例如先查天气获取气温，再用计算工具对气温做运算。

### 4.4.2 多工具调用流程

以下是一个典型的多工具调用流程。用户问："北京今天气温多少？如果气温乘以 2 是多少？"

```mermaid
sequenceDiagram
    participant U as 用户
    participant A as Agent
    participant T1 as get_weather
    participant T2 as calculate

    U->>A: 北京今天气温多少？<br/>如果气温乘以 2 是多少？
    A->>T1: get_weather(city="北京")
    T1-->>A: {"temp": 22, "condition": "晴"}
    A->>T2: calculate(expression="22 * 2")
    T2-->>A: {"result": 44}
    A->>U: 北京今天气温 22°C，晴。<br/>气温乘以 2 等于 44°C。
```

注意这里的关键：Agent **自动识别**出第二个问题依赖第一个问题的结果，因此采用串行调用。这种多步推理和工具编排能力，正是 Agent 的核心价值。

### 4.4.3 工具间的依赖管理

在更复杂的场景中，工具之间可能形成依赖图：

```mermaid
graph TD
    A[查询用户信息] --> B[查询订单列表]
    A --> C[查询账户余额]
    B --> D[计算退款金额]
    C --> D
    D --> E[执行退款]
```

模型需要理解这种依赖关系，按正确的顺序调用工具。好消息是，主流 LLM 在多轮工具调用中表现越来越好——只要工具描述清晰，模型通常能正确编排调用顺序。

---

## 4.5 实践：构建一个多工具 Agent

理论讲完，我们来动手写一个完整的多工具 Agent。完整代码见 `code/ch04/multi_tool_agent.py`，这里逐步讲解核心部分。

### 4.5.1 定义工具

我们定义三个工具：天气查询、数学计算和知识库搜索。

```python
# 工具定义（JSON Schema 格式）
TOOLS = [
    {
        "name": "get_weather",
        "description": "查询指定城市的当前天气。当用户询问天气、气温、是否下雨等问题时使用。",
        "input_schema": {
            "type": "object",
            "properties": {
                "city": {
                    "type": "string",
                    "description": "要查询的城市名称，例如 '北京'、'上海'"
                }
            },
            "required": ["city"]
        }
    },
    {
        "name": "calculate",
        "description": "计算数学表达式的结果。当需要精确的数学计算时使用。支持加减乘除和常见数学函数。",
        "input_schema": {
            "type": "object",
            "properties": {
                "expression": {
                    "type": "string",
                    "description": "数学表达式，例如 '2 + 3 * 4' 或 'sqrt(144)'"
                }
            },
            "required": ["expression"]
        }
    },
    {
        "name": "search_knowledge",
        "description": "在知识库中搜索信息。当用户询问百科知识、概念解释等问题时使用。",
        "input_schema": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "搜索关键词或问题"
                }
            },
            "required": ["query"]
        }
    }
]
```

### 4.5.2 实现工具函数

每个工具对应一个 Python 函数。注意 `calculate` 使用安全的表达式求值，而非危险的 `eval()`：

```python
import ast
import math
import operator

def calculate(expression: str) -> str:
    """安全地计算数学表达式（不使用 eval）。"""
    # 支持的运算符和函数
    SAFE_OPS = {
        ast.Add: operator.add,
        ast.Sub: operator.sub,
        ast.Mult: operator.mul,
        ast.Div: operator.truediv,
        ast.Pow: operator.pow,
    }
    SAFE_FUNCS = {"sqrt": math.sqrt, "abs": abs, "sin": math.sin, "cos": math.cos}

    def _eval_node(node):
        if isinstance(node, ast.Constant):
            return node.value
        elif isinstance(node, ast.BinOp):
            left = _eval_node(node.left)
            right = _eval_node(node.right)
            return SAFE_OPS[type(node.op)](left, right)
        elif isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
            return -_eval_node(node.operand)
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            func = SAFE_FUNCS.get(node.func.id)
            if func:
                args = [_eval_node(a) for a in node.args]
                return func(*args)
        raise ValueError(f"不支持的表达式: {ast.dump(node)}")

    tree = ast.parse(expression, mode="eval")
    result = _eval_node(tree.body)
    return str(result)
```

### 4.5.3 Agent 主循环

Agent 的核心是一个循环：发消息给模型 -> 检查是否有工具调用 -> 执行工具 -> 把结果送回模型 -> 重复，直到模型给出最终文本回复。

```python
def agent_loop(user_message: str) -> str:
    """Agent 主循环：持续调用工具直到模型给出最终回复。"""
    messages = [{"role": "user", "content": user_message}]

    while True:
        response = client.messages.create(
            model="claude-sonnet-4-20250514",
            max_tokens=1024,
            tools=TOOLS,
            messages=messages,
        )

        # 如果模型不再调用工具，返回最终文本
        if response.stop_reason == "end_turn":
            return extract_text(response)

        # 处理工具调用
        tool_results = []
        for block in response.content:
            if block.type == "tool_use":
                result = execute_tool(block.name, block.input)
                tool_results.append({
                    "type": "tool_result",
                    "tool_use_id": block.id,
                    "content": result,
                })

        # 把 assistant 的回复和工具结果都加入消息历史
        messages.append({"role": "assistant", "content": response.content})
        messages.append({"role": "user", "content": tool_results})
```

这个循环结构虽然简单，但已经是生产级 Agent 的骨架。所有复杂的 Agent 框架，底层都是这个模式的变体。

### 4.5.4 运行效果

运行完整脚本并输入测试问题：

```
用户: 北京今天气温多少？如果气温乘以 2 是多少？

[调用工具] get_weather(city="北京")
[工具结果] 北京 | 晴 | 气温: 22°C | 湿度: 45%

[调用工具] calculate(expression="22 * 2")
[工具结果] 44

助手: 北京今天的天气是晴天，气温为 22°C，湿度 45%。
气温乘以 2 的结果是 44°C。
```

模型先调用 `get_weather` 获取气温，再用 `calculate` 完成乘法——这就是多工具串行协作的实际效果。

---

## 4.6 工具设计模式

当你的 Agent 工具越来越多时，如何设计工具集就成了架构层面的问题。这里介绍三个实用的设计模式。

### 4.6.1 原子工具 vs 组合工具

**原子工具**只做一件事：

```
get_user(user_id) -> 用户信息
get_orders(user_id) -> 订单列表
cancel_order(order_id) -> 取消结果
```

**组合工具**封装了多步操作：

```
cancel_latest_order(user_id) -> 查询用户 -> 查最新订单 -> 取消 -> 返回结果
```

| 维度 | 原子工具 | 组合工具 |
|------|---------|---------|
| 灵活性 | 高，模型可自由组合 | 低，只能按预设流程 |
| 调用次数 | 多，每步一次调用 | 少，一次搞定 |
| 出错定位 | 容易，知道哪步出错 | 困难，黑盒内部失败 |
| 适用场景 | 通用 Agent | 高频固定流程 |

**建议**：优先提供原子工具，让模型自行编排。只有当某个操作组合被高频使用且模型经常编排失败时，才封装为组合工具。

### 4.6.2 工具粒度的权衡

工具太细（如把"读文件"拆成"打开文件"+"读取一行"+"关闭文件"），模型调用负担重，容易出错。工具太粗（如一个"万能查询"工具，接收自然语言查所有东西），则丧失了结构化的优势。

实践中的经验法则：**一个工具对应一个用户可以理解的"动作"**。用户会说"帮我查天气"，不会说"帮我建立 HTTP 连接然后解析 JSON"——这就是合适的粒度。

### 4.6.3 动态工具注册

不是所有工具都应该在每次对话中出现。工具列表越长，模型选择越困难，调用准确率越低。

**动态工具注册**根据上下文提供不同的工具集：

```python
def get_tools_for_context(user_role: str, conversation_topic: str) -> list:
    """根据用户角色和对话主题动态选择工具集。"""
    tools = [SEARCH_TOOL, CALCULATE_TOOL]  # 基础工具始终可用

    if user_role == "admin":
        tools.extend([DELETE_USER_TOOL, MODIFY_CONFIG_TOOL])

    if conversation_topic == "order":
        tools.extend([QUERY_ORDER_TOOL, CANCEL_ORDER_TOOL, REFUND_TOOL])
    elif conversation_topic == "technical":
        tools.extend([CODE_EXEC_TOOL, LOG_QUERY_TOOL])

    return tools
```

这个模式有两个好处：
1. **减少模型的选择负担**，提高调用准确率。
2. **实现权限控制**，普通用户看不到管理员工具。

---

## 4.7 小结

本章覆盖了工具使用的完整链路：

1. **为什么需要工具**：LLM 只能生成文本，工具让它能感知和操作外部世界。
2. **工具描述**：用 JSON Schema 精确定义，`description` 要说明"何时使用"，参数要用 `enum` 和类型约束。
3. **错误处理**：将错误信息返回给模型让它自我纠正，区分暂时性错误和永久性错误。
4. **多工具协作**：模型能自行编排串行和并行调用，关键是工具描述要清晰。
5. **设计模式**：优先原子工具，合理控制粒度，根据上下文动态提供工具集。

工具使用是 Agent 能力的倍增器。一个设计良好的工具集，配合清晰的工具描述，能让 Agent 的实用性产生质的飞跃。下一章我们将进入 **MCP（模型上下文协议）**——一个标准化的工具连接协议，解决 Agent 与工具集成的 M×N 问题。

---

**练习题**

1. 为一个"电商客服 Agent"设计 5 个工具，写出完整的 JSON Schema 定义。思考每个工具的 `description` 应该如何引导模型正确使用。
2. 修改本章的多工具 Agent 代码，增加一个 `get_time(timezone)` 工具，并测试问题"东京现在几点？和北京差几个小时？"。
3. 实现一个动态工具注册机制：当用户说"我是管理员"时，额外提供一个 `delete_record(id)` 工具。思考这种方式的安全隐患是什么。
