# 第 8 章：多 Agent 系统

> 一个人走得快，一群人走得远。当单个 Agent 遇到能力瓶颈时，多个 Agent 协作往往能解决更复杂的问题。本章探讨多 Agent 系统的架构模式、通信机制，并使用 Claude Agent SDK 构建一个完整的多 Agent 应用。

---

## 8.1 为什么需要多个 Agent

### 单 Agent 的瓶颈

在前面的章节中，我们构建的都是单个 Agent 系统——一个 Agent 承担所有职责：理解用户意图、制定计划、调用工具、生成最终结果。这在简单任务中运行良好，但当任务变得复杂时，单 Agent 架构会遇到三个核心瓶颈：

| 瓶颈 | 表现 | 根因 |
|:------|:------|:------|
| **上下文窗口压力** | 需要同时装入多领域知识、工具描述和中间结果，上下文迅速耗尽 | 一个 Agent 承载了太多信息 |
| **专业能力受限** | System Prompt 试图覆盖所有场景，导致每个场景的指令都不够精细 | 一份 Prompt 不可能面面俱到 |
| **推理链过长** | 复杂任务需要数十步推理，错误在链条中逐步放大 | 中间没有校验和纠偏机制 |

想象一下：你让一个 Agent 完成"调研某个技术主题，写一篇深度博客，并确保技术准确性"。这个任务至少需要三种不同的能力——信息检索、内容创作、技术审校。如果一个 Agent 同时扮演这三个角色，它的 System Prompt 会变得冗长而模糊，每个子任务的完成质量都会打折扣。

### 分工的价值

解决方案很直觉：**分工**。就像现实中的团队协作——研究员收集资料、作者撰写文章、编辑审校改进——每个人专注自己最擅长的部分，最终产出远超一个人单干的效果。

多 Agent 系统的核心思想就是这样：

- **每个 Agent 有精简的 System Prompt**，只关注一个领域
- **每个 Agent 的上下文窗口只装必要信息**，不会被无关内容占满
- **Agent 之间通过明确的接口传递信息**，减少歧义

这并不意味着所有场景都需要多 Agent。如果任务足够简单，单 Agent 是更好的选择——更少的组件意味着更少的出错环节。多 Agent 系统的适用场景是：**任务天然可以分解为多个独立子任务，且每个子任务需要不同的专业能力。**

---

## 8.2 多 Agent 架构模式

多 Agent 系统并不是把几个 Agent 随意组合在一起。根据 Agent 之间的协作方式，业界总结出了几种经典的架构模式。

### Orchestrator-Worker 模式

这是最常见的模式。一个 **Orchestrator（协调者）** 负责理解全局任务、分配子任务、整合结果；多个 **Worker（工作者）** 各自完成被分配的子任务。

```mermaid
graph TD
    用户[用户] -->|输入任务| O[Orchestrator<br/>协调者 Agent]
    O -->|分配子任务 A| W1[Worker A<br/>研究员]
    O -->|分配子任务 B| W2[Worker B<br/>写作者]
    O -->|分配子任务 C| W3[Worker C<br/>审校者]
    W1 -->|返回结果| O
    W2 -->|返回结果| O
    W3 -->|返回结果| O
    O -->|整合输出| 用户
```

**适用场景**：任务可以分解为多个独立子任务，且需要集中协调。例如客服系统中，协调者判断问题类型后分发给退款、物流、技术支持等专业 Agent。

### Pipeline 模式

Agent 按固定顺序串联，前一个 Agent 的输出是后一个 Agent 的输入。就像工厂流水线一样。

```mermaid
graph LR
    输入[原始输入] --> A1[Agent 1<br/>数据采集]
    A1 -->|采集结果| A2[Agent 2<br/>数据清洗]
    A2 -->|干净数据| A3[Agent 3<br/>分析推理]
    A3 -->|分析报告| A4[Agent 4<br/>报告生成]
    A4 --> 输出[最终报告]
```

**适用场景**：任务有明确的先后依赖关系。例如内容生产流水线：素材收集 -> 初稿撰写 -> 编辑润色 -> 排版发布。

### Debate（辩论）模式

多个 Agent 针对同一个问题独立给出分析，然后通过一个裁判 Agent 综合各方观点得出最终结论。

```mermaid
graph TD
    问题[待决策问题] --> A1[Agent A<br/>乐观派]
    问题 --> A2[Agent B<br/>悲观派]
    问题 --> A3[Agent C<br/>中立派]
    A1 -->|乐观分析| J[裁判 Agent<br/>综合判断]
    A2 -->|风险分析| J
    A3 -->|客观分析| J
    J --> 结论[最终结论]
```

**适用场景**：需要多角度分析的决策场景。例如投资分析、技术方案选型、代码审查中的设计争议。

### Hierarchical（层级）模式

多层级的 Agent 树结构。高层 Agent 做战略级决策，中层 Agent 做战术级分解，底层 Agent 做具体执行。

```mermaid
graph TD
    CEO[总监 Agent<br/>战略规划] --> M1[经理 Agent A<br/>前端模块]
    CEO --> M2[经理 Agent B<br/>后端模块]
    M1 --> W1[执行 Agent<br/>UI 开发]
    M1 --> W2[执行 Agent<br/>样式调整]
    M2 --> W3[执行 Agent<br/>API 开发]
    M2 --> W4[执行 Agent<br/>数据库设计]
```

**适用场景**：大型复杂项目，需要多层分解。例如完整的软件开发项目，从架构设计到模块实现到单元测试。

### 模式对比

| 模式 | 协作方式 | 优点 | 缺点 | 典型场景 |
|:------|:---------|:------|:------|:---------|
| **Orchestrator-Worker** | 中心化协调 | 灵活、易于扩展新 Worker | Orchestrator 是单点瓶颈 | 客服系统、任务分发 |
| **Pipeline** | 顺序串联 | 流程清晰、易于调试 | 不灵活、前序错误会传播 | 数据处理流水线、内容生产 |
| **Debate** | 并行+仲裁 | 结论更全面、减少偏见 | 成本高（多次推理） | 决策分析、风险评估 |
| **Hierarchical** | 树形层级 | 可管理大规模复杂任务 | 层级多导致通信开销大 | 大型项目管理 |

在实际工程中，这些模式经常混合使用。例如一个 Orchestrator-Worker 系统中，某个 Worker 内部可能是一个 Pipeline。选择哪种模式取决于你的任务结构——**让架构匹配任务的自然分解方式。**

---

## 8.3 Agent 间通信

多个 Agent 之间如何交换信息？这是多 Agent 系统设计中的关键问题。主要有三种通信方式：

### 消息传递

最直接的方式：Agent A 将一段文本消息发送给 Agent B。消息内容通常是自然语言或结构化的 JSON。

```python
# 伪代码示意
researcher_output = await researcher_agent.run("调研 Flow Matching 技术")
writer_input = f"请根据以下素材撰写博客文章：\n{researcher_output}"
article = await writer_agent.run(writer_input)
```

优点是简单直觉，缺点是信息量大时消息体积膨胀，且没有共享的全局视图。

### 共享状态

多个 Agent 通过一个共享的数据结构（字典、数据库、文件系统）交换信息。每个 Agent 从共享状态中读取自己需要的输入，完成后将结果写回。

```python
# 伪代码示意
shared_state = {"topic": "Flow Matching", "materials": None, "draft": None, "final": None}

# Researcher 读取 topic，写入 materials
shared_state["materials"] = await researcher_agent.run(shared_state["topic"])

# Writer 读取 materials，写入 draft
shared_state["draft"] = await writer_agent.run(shared_state["materials"])
```

优点是所有 Agent 能看到全局状态，便于协调；缺点是需要管理并发访问和状态一致性。

### 工具委托

将一个 Agent 包装成另一个 Agent 的工具。当 Agent A 需要某种专业能力时，它"调用" Agent B，就像调用一个函数一样。

```mermaid
graph LR
    O[Orchestrator Agent] -->|调用工具: 'research'| R[Researcher Agent]
    O -->|调用工具: 'write'| W[Writer Agent]
    O -->|调用工具: 'edit'| E[Editor Agent]
```

这是 Claude Agent SDK 采用的主要方式。Orchestrator 拥有若干自定义工具，每个工具的实现是启动一个子 Agent 并返回其结果。这种方式的好处是：

- **封装性好**：每个子 Agent 是一个独立的黑盒，有自己的 System Prompt 和上下文
- **上下文隔离**：子 Agent 的工作内容不会污染 Orchestrator 的上下文
- **自然集成**：对 Orchestrator 来说，调用子 Agent 和调用普通工具没有区别

---

## 8.4 用 Claude Agent SDK 构建多 Agent 系统

### SDK 回顾

Claude Agent SDK 是 Claude Code 的 Python SDK，核心 API 包括：

- **`query()`**：发送一次性查询，返回流式响应
- **`ClaudeSDKClient`**：有状态的交互式客户端
- **`@tool` 装饰器**：定义自定义工具
- **`create_sdk_mcp_server()`**：创建进程内 MCP 工具服务器
- **`ClaudeAgentOptions`**：配置 Agent 行为（System Prompt、可用工具、权限等）

### 多 Agent 的关键：自定义工具 + 嵌套查询

Claude Agent SDK 实现多 Agent 的核心思路是：**把子 Agent 封装为自定义工具**。Orchestrator Agent 通过调用这些工具来驱动子 Agent 工作。

```python
from claude_agent_sdk import query, tool, ClaudeAgentOptions, AssistantMessage, TextBlock

# 定义一个"研究员"工具，内部启动一个子 Agent
@tool("research", "调研指定技术主题，返回结构化素材", {"topic": str})
async def research_tool(args):
    result_text = ""
    async for msg in query(
        prompt=f"请深入调研以下主题并整理关键信息：{args['topic']}",
        options=ClaudeAgentOptions(
            system_prompt="你是一位技术研究员，擅长收集和整理技术资料。",
            max_turns=3
        )
    ):
        if isinstance(msg, AssistantMessage):
            for block in msg.content:
                if isinstance(block, TextBlock):
                    result_text += block.text
    return {"content": [{"type": "text", "text": result_text}]}
```

当 Orchestrator 调用 `research` 工具时，SDK 会启动一个独立的子 Agent 会话来执行调研任务。这个子 Agent 有自己的 System Prompt（"你是一位技术研究员"）、自己的上下文窗口、自己的工具集。它的工作结果通过工具返回值传回 Orchestrator。

### Agent 定义的核心要素

每个 Agent 的定义由以下要素组成：

| 要素 | 作用 | 示例 |
|:------|:------|:------|
| **system_prompt** | 定义 Agent 的角色和行为规范 | "你是一位技术编辑，负责审校文章" |
| **max_turns** | 限制 Agent 的最大推理轮数 | 研究任务设 5，简单任务设 1 |
| **allowed_tools** | Agent 可使用的工具白名单 | 研究员可用 `Bash`、`Read`；写作者只需文本生成 |
| **mcp_servers** | 挂载自定义工具服务器 | 为 Orchestrator 挂载子 Agent 工具 |

### Hooks：行为控制

Hooks 是在 Agent 执行过程中插入的拦截器，用于安全约束和行为控制：

```python
from claude_agent_sdk import HookMatcher

async def block_dangerous_commands(input_data, tool_use_id, context):
    """阻止危险的 Bash 命令"""
    if input_data["tool_name"] == "Bash":
        command = input_data["tool_input"].get("command", "")
        dangerous = ["rm -rf", "DROP TABLE", "format"]
        for pattern in dangerous:
            if pattern in command:
                return {
                    "hookSpecificOutput": {
                        "hookEventName": "PreToolUse",
                        "permissionDecision": "deny",
                        "permissionDecisionReason": f"已拦截危险命令: {pattern}",
                    }
                }
    return {}

options = ClaudeAgentOptions(
    hooks={
        "PreToolUse": [
            HookMatcher(matcher="Bash", hooks=[block_dangerous_commands]),
        ]
    }
)
```

这对多 Agent 系统尤为重要——当多个 Agent 各自拥有工具调用能力时，安全边界必须明确。

---

## 8.5 实践：技术博客写作团队

现在让我们用 Claude Agent SDK 构建一个完整的多 Agent 系统。场景是一个"技术博客写作团队"，包含三个专业 Agent 和一个 Orchestrator：

```mermaid
graph TD
    用户[用户输入主题] --> O[Orchestrator<br/>协调者]
    O -->|"调用 research 工具"| R[Researcher Agent<br/>技术研究员]
    R -->|返回调研素材| O
    O -->|"调用 write 工具"| W[Writer Agent<br/>技术作者]
    W -->|返回文章初稿| O
    O -->|"调用 edit 工具"| E[Editor Agent<br/>技术编辑]
    E -->|返回审校意见| O
    O -->|最终文章| 用户
```

**执行流程**：
1. 用户给出博客主题
2. Orchestrator 调用 Researcher 收集技术素材
3. Orchestrator 将素材传给 Writer 撰写初稿
4. Orchestrator 将初稿传给 Editor 审校
5. 如果 Editor 提出重大修改意见，Orchestrator 可能让 Writer 修改
6. 最终输出定稿文章

完整代码见 `code/ch08/blog_team.py`，核心结构如下：

```python
import anyio
from claude_agent_sdk import (
    query, tool, create_sdk_mcp_server,
    ClaudeAgentOptions, AssistantMessage, TextBlock,
)


# ── 辅助函数：运行子 Agent 并收集文本结果 ──────────────────────

async def run_sub_agent(prompt: str, system_prompt: str, max_turns: int = 3) -> str:
    """启动一个子 Agent，收集其全部文本输出。"""
    parts: list[str] = []
    async for msg in query(
        prompt=prompt,
        options=ClaudeAgentOptions(
            system_prompt=system_prompt,
            max_turns=max_turns,
        ),
    ):
        if isinstance(msg, AssistantMessage):
            for block in msg.content:
                if isinstance(block, TextBlock):
                    parts.append(block.text)
    return "".join(parts)


# ── 定义三个 Worker Agent 的工具 ────────────────────────────

@tool(
    "research",
    "调研指定技术主题，返回结构化的技术素材（关键概念、核心原理、代码示例、参考来源）",
    {"topic": str},
)
async def research_tool(args):
    result = await run_sub_agent(
        prompt=f"请深入调研以下技术主题，整理出关键概念、核心原理、"
               f"典型应用场景和代码示例：\n\n{args['topic']}",
        system_prompt=(
            "你是一位资深技术研究员。你的任务是收集和整理技术资料。"
            "输出应包含：1) 核心概念定义 2) 技术原理 "
            "3) 实际应用场景 4) 关键代码片段。"
            "确保信息准确、有深度，适合写技术博客使用。"
        ),
        max_turns=3,
    )
    return {"content": [{"type": "text", "text": result}]}


@tool(
    "write_article",
    "根据调研素材撰写技术博客文章",
    {"materials": str, "topic": str},
)
async def write_tool(args):
    result = await run_sub_agent(
        prompt=f"请根据以下素材，撰写一篇关于「{args['topic']}」的技术博客文章。\n\n"
               f"素材：\n{args['materials']}",
        system_prompt=(
            "你是一位技术博客作者，擅长将复杂技术概念写成通俗易懂的文章。"
            "文章要求：1) 标题吸引人 2) 开头引入问题 3) 中间深入浅出讲解 "
            "4) 包含代码示例 5) 结尾总结要点。"
            "使用 Markdown 格式，语言风格亲切专业。"
        ),
        max_turns=3,
    )
    return {"content": [{"type": "text", "text": result}]}


@tool(
    "edit_article",
    "审校技术文章，检查准确性、可读性和结构，返回修改建议或定稿",
    {"article": str},
)
async def edit_tool(args):
    result = await run_sub_agent(
        prompt=f"请审校以下技术博客文章，检查技术准确性、逻辑连贯性、"
               f"语言表达和结构完整性：\n\n{args['article']}",
        system_prompt=(
            "你是一位资深技术编辑。你的任务是审校文章并提出具体修改建议。"
            "审校要点：1) 技术事实是否准确 2) 逻辑是否连贯 "
            "3) 代码示例是否正确 4) 表达是否清晰 5) 结构是否完整。"
            "如果文章质量良好，输出定稿版本并标注 [APPROVED]。"
            "如果需要大幅修改，列出具体修改建议并标注 [NEEDS_REVISION]。"
        ),
        max_turns=2,
    )
    return {"content": [{"type": "text", "text": result}]}


# ── 组装 Orchestrator ────────────────────────────────────

async def main():
    # 将三个 Worker 工具注册到一个 MCP Server
    worker_server = create_sdk_mcp_server(
        name="blog-team",
        version="1.0.0",
        tools=[research_tool, write_tool, edit_tool],
    )

    # Orchestrator 的配置
    orchestrator_options = ClaudeAgentOptions(
        system_prompt=(
            "你是一个技术博客写作团队的协调者。你有三个工具可用：\n"
            "1. research — 调用研究员调研技术主题\n"
            "2. write_article — 调用作者撰写文章\n"
            "3. edit_article — 调用编辑审校文章\n\n"
            "工作流程：先调研，再写作，最后审校。"
            "如果编辑返回 [NEEDS_REVISION]，将修改建议连同原文交给作者修改，"
            "然后再次审校，最多迭代两轮。"
            "最终将定稿文章完整输出给用户。"
        ),
        max_turns=10,
        mcp_servers={"blog-team": worker_server},
        allowed_tools=[
            "mcp__blog-team__research",
            "mcp__blog-team__write_article",
            "mcp__blog-team__edit_article",
        ],
    )

    # 启动 Orchestrator
    topic = "Python 中的异步编程：从 asyncio 到实战"

    print(f"=== 技术博客写作团队 ===")
    print(f"主题：{topic}\n")

    async for msg in query(
        prompt=f"请为以下主题创作一篇高质量的技术博客文章：{topic}",
        options=orchestrator_options,
    ):
        if isinstance(msg, AssistantMessage):
            for block in msg.content:
                if isinstance(block, TextBlock):
                    print(block.text, end="", flush=True)

    print("\n\n=== 完成 ===")


if __name__ == "__main__":
    anyio.run(main)
```

### 关键设计决策解析

**为什么用 `@tool` + `create_sdk_mcp_server` 而不是直接嵌套 `query()`？**

直接嵌套 `query()` 当然可行，但用工具封装有几个好处：
1. **Orchestrator 自主决策**——它根据任务情况决定是否调用、何时调用、以什么参数调用每个 Worker
2. **上下文隔离**——每个 Worker 在独立的会话中运行，不会占用 Orchestrator 的上下文窗口
3. **可组合性**——Worker 工具可以被不同的 Orchestrator 复用

**`max_turns` 的设置策略**：
- Researcher 设为 3：可能需要多次工具调用来收集信息
- Writer 设为 3：通常一次性生成即可，多留一些余量
- Editor 设为 2：审校任务相对聚焦
- Orchestrator 设为 10：需要协调多轮交互，包括可能的修改迭代

### 运行效果

执行 `python blog_team.py` 后，你会看到类似如下的执行过程：

```
=== 技术博客写作团队 ===
主题：Python 中的异步编程：从 asyncio 到实战

[Orchestrator] 首先调用 research 工具调研主题...
[Researcher]   收集 asyncio 核心概念、事件循环、协程、并发模式...
[Orchestrator] 素材收集完毕，调用 write_article 撰写初稿...
[Writer]       根据素材撰写博客文章...
[Orchestrator] 初稿完成，调用 edit_article 审校...
[Editor]       检查技术准确性... 发现代码示例需要修正 [NEEDS_REVISION]
[Orchestrator] 需要修改，将建议发回 Writer...
[Writer]       根据审校意见修改文章...
[Editor]       再次审校... 质量达标 [APPROVED]
[Orchestrator] 输出定稿文章

# Python 异步编程完全指南：从 asyncio 入门到实战
...（完整的博客文章）...

=== 完成 ===
```

实际输出中不会有方括号里的标注——这里只是为了展示执行流程。你看到的会是 Orchestrator 的最终输出，包含完整的博客文章。

---

## 8.6 多 Agent 系统的挑战

多 Agent 系统不是银弹。在享受分工带来的好处的同时，你也必须面对以下挑战：

### 通信开销

每次 Agent 间的信息传递都会消耗 token。在 Orchestrator-Worker 模式中，Orchestrator 需要接收每个 Worker 的完整输出，然后在下一次工具调用时把必要的上下文传给下一个 Worker。如果 Worker 输出冗长，通信成本会快速增长。

**应对策略**：让每个 Worker 输出结构化、精简的结果。在 Worker 的 System Prompt 中明确要求输出格式和长度限制。

### 一致性问题

多个 Agent 各自推理，可能产生矛盾的结果。例如 Researcher 提供的数据和 Writer 在文章中引用的数据不一致，或者不同 Agent 对同一概念使用了不同的术语。

**应对策略**：
- 在 Orchestrator 层做一致性校验
- 通过共享的术语表或风格指南约束各 Agent
- Editor Agent 专门检查全文一致性

### 调试困难

当最终输出不符合预期时，问题可能出在任何一个 Agent 身上。是 Researcher 提供了错误的素材？是 Writer 曲解了素材？还是 Orchestrator 给出了模糊的指令？

**应对策略**：
- 记录每个 Agent 的输入和输出（日志），便于回溯
- 逐个 Agent 单独测试，确认各自行为正常
- 使用 Claude Agent SDK 的 Hook 机制在关键节点插入检查点

```python
async def log_tool_calls(input_data, tool_use_id, context):
    """记录所有工具调用，用于调试"""
    tool_name = input_data["tool_name"]
    print(f"[DEBUG] 调用工具: {tool_name}, ID: {tool_use_id}")
    return {}

options = ClaudeAgentOptions(
    hooks={
        "PreToolUse": [
            HookMatcher(matcher="*", hooks=[log_tool_calls]),
        ]
    }
)
```

### 成本控制

多个 Agent 意味着多次 LLM 调用。一个 Orchestrator + 3 个 Worker 的系统，完成一次任务可能需要 8-15 次 API 调用。如果任务涉及修改迭代，调用次数还会更多。

**应对策略**：
- **分层模型选择**：不是所有 Agent 都需要最强的模型。Orchestrator 需要强推理能力（用 Sonnet/Opus），但简单的格式检查 Agent 可以用 Haiku
- **限制迭代次数**：通过 `max_turns` 和 Orchestrator 的 System Prompt 控制最大迭代轮数
- **缓存机制**：对相同或相似的子任务结果进行缓存

| 优化手段 | 效果 | 实现难度 |
|:---------|:------|:---------|
| 分层模型选择 | 成本降低 50-70% | 低 |
| 限制迭代次数 | 成本可预测 | 低 |
| 精简 Worker 输出 | 减少 token 消耗 | 中 |
| 结果缓存 | 避免重复计算 | 中 |

### 错误传播

Pipeline 模式中，如果上游 Agent 产出了低质量的结果，下游 Agent 很难弥补。这就是"垃圾进，垃圾出"（Garbage In, Garbage Out）。

**应对策略**：在关键节点加入质量检查。例如在 Researcher 输出后、Writer 开始前，加一个验证步骤确认素材质量达标。

---

## 8.7 设计原则与最佳实践

基于实践经验，总结以下多 Agent 系统的设计原则：

**1. 从单 Agent 开始，必要时才拆分**

不要为了多 Agent 而多 Agent。先用单 Agent 实现，观察哪些环节是瓶颈，再有针对性地拆分。过早拆分会增加不必要的复杂性。

**2. 每个 Agent 职责单一**

一个 Agent 只做一件事，并把它做好。System Prompt 应该简短聚焦，而不是长达数页的万能指南。

**3. 定义清晰的接口**

Agent 之间传递什么格式的数据？输出的结构是什么？这些都应该在 System Prompt 和工具描述中明确规定。模糊的接口会导致不可预测的行为。

**4. 让 Orchestrator 保持轻量**

Orchestrator 应该专注于协调，而不是亲自做具体工作。它的 System Prompt 描述的是"何时调用哪个 Worker"，而不是"如何做研究/写作/审校"。

**5. 为失败做准备**

任何 Agent 都可能产出不理想的结果。设计重试逻辑、降级方案和超时机制。在 Orchestrator 层面做兜底处理。

---

## 8.8 小结

本章介绍了多 Agent 系统的核心概念和实践方法：

- **动机**：单 Agent 在复杂任务中面临上下文压力、能力受限和推理链过长的瓶颈，分工协作是自然的解决方案
- **架构模式**：Orchestrator-Worker、Pipeline、Debate、Hierarchical 四种模式各有适用场景，实际中常混合使用
- **通信方式**：消息传递、共享状态、工具委托三种方式，Claude Agent SDK 主要采用工具委托
- **SDK 实践**：通过 `@tool` + `create_sdk_mcp_server()` 将子 Agent 封装为工具，由 Orchestrator 自主调度
- **挑战**：通信开销、一致性、调试困难、成本控制是必须面对的现实问题

多 Agent 系统的设计哲学可以用一句话概括：**专注产生专业，协作产生智慧。** 每个 Agent 做好自己最擅长的事，通过清晰的接口协作，就能解决单个 Agent 无法胜任的复杂任务。

在下一章中，我们将探讨 **Agent Skills**——如何将 Agent 的能力模块化、可复用，让 Agent 不只"会做事"，还能"做得好"。

---

> **本章配套代码**：`code/ch08/blog_team.py` — 完整的技术博客写作团队多 Agent 系统实现。
