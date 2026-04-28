# 第 5 章：MCP——模型上下文协议

> "任何足够先进的协议，都会从混乱中创造秩序。"

在前几章中，我们已经了解了 Function Calling 如何让大语言模型调用外部工具。但在实际工程中，一个尖锐的问题很快浮出水面：**每个 AI 应用都需要自己实现一套工具集成代码**。MCP（Model Context Protocol，模型上下文协议）正是为解决这个问题而生的开放标准。本章将从动机出发，深入讲解 MCP 的架构、原语、通信流程，并带你从零实现一个完整的 MCP Server。

---

## 5.1 为什么需要 MCP

### 5.1.1 M×N 集成困境

假设市面上有 M 个 AI 应用（Claude Desktop、VS Code Copilot、Cursor、自研 Agent 等），同时有 N 个外部工具和数据源（GitHub、Slack、数据库、文件系统、日历等）。如果每个应用都要单独对接每个工具，整个生态需要维护 **M × N** 套集成代码：

```mermaid
graph LR
    subgraph AI应用
        A1[Claude Desktop]
        A2[VS Code Copilot]
        A3[自研Agent]
    end
    subgraph 工具/数据源
        T1[GitHub]
        T2[Slack]
        T3[数据库]
        T4[文件系统]
    end
    A1 --- T1
    A1 --- T2
    A1 --- T3
    A1 --- T4
    A2 --- T1
    A2 --- T2
    A2 --- T3
    A2 --- T4
    A3 --- T1
    A3 --- T2
    A3 --- T3
    A3 --- T4
```

这 12 条连线中的每一条都是一套独立的集成代码——不同的认证方式、不同的数据格式、不同的错误处理。这与 Web 开发早期浏览器兼容性问题如出一辙。

### 5.1.2 MCP 的愿景：AI 界的 USB-C

MCP 的核心思想是引入一个**标准化的中间协议层**，将 M × N 问题降维为 **M + N** 问题：

```mermaid
graph LR
    subgraph AI应用
        A1[Claude Desktop]
        A2[VS Code Copilot]
        A3[自研Agent]
    end
    MCP[MCP 协议层]
    subgraph 工具/数据源
        T1[GitHub Server]
        T2[Slack Server]
        T3[数据库 Server]
        T4[文件系统 Server]
    end
    A1 --- MCP
    A2 --- MCP
    A3 --- MCP
    MCP --- T1
    MCP --- T2
    MCP --- T3
    MCP --- T4
```

这个类比非常直观：

| 类比对象 | 解决的问题 | 之前 | 之后 |
|---------|-----------|------|------|
| **USB-C** | 设备与配件的连接 | 每个厂商一种接口 | 一种接口通吃 |
| **LSP** | 编辑器与语言服务的对接 | 每个编辑器 × 每种语言 | 编辑器只需实现 LSP Client |
| **MCP** | AI 应用与工具/数据的对接 | 每个 AI 应用 × 每种工具 | AI 应用只需实现 MCP Client |

LSP（Language Server Protocol）是一个特别贴切的先例。在 LSP 出现之前，每个编辑器都要为每种编程语言单独编写语法高亮、自动补全、跳转定义等功能。微软在 2016 年推出 LSP 后，语言开发者只需写一个 Language Server，所有支持 LSP 的编辑器都能受益。MCP 对 AI 生态做了完全相同的事情。

### 5.1.3 MCP 的定位

MCP 由 Anthropic 于 2024 年 11 月以开放标准形式发布，采用 JSON-RPC 2.0 作为通信格式。它**不是**一个具体的产品，而是一套**协议规范**——任何人都可以实现 MCP Client 或 Server。截至 2025 年，已有数千个社区贡献的 MCP Server，覆盖从 GitHub 到 Figma、从 PostgreSQL 到 Google Drive 的各种服务。

---

## 5.2 MCP 架构

MCP 采用经典的客户端-服务器架构，由三个核心角色组成：

```mermaid
graph TB
    subgraph 宿主进程 Host
        LLM[大语言模型]
        C1[MCP Client 1]
        C2[MCP Client 2]
        C3[MCP Client 3]
        LLM --- C1
        LLM --- C2
        LLM --- C3
    end
    C1 -->|stdio| S1[MCP Server A<br/>本地文件系统]
    C2 -->|stdio| S2[MCP Server B<br/>GitHub]
    C3 -->|Streamable HTTP| S3[MCP Server C<br/>远程数据库]

    S1 --- F1[本地文件]
    S2 --- F2[GitHub API]
    S3 --- F3[PostgreSQL]
```

### Host（宿主）

宿主是面向用户的 AI 应用程序，例如 Claude Desktop、Claude Code、Cursor 等。宿主负责：
- 管理一个或多个 MCP Client 实例
- 将 MCP Server 暴露的能力（工具、资源等）注入到 LLM 的上下文中
- 执行安全策略，决定哪些操作需要用户确认

### Client（客户端）

MCP Client 是宿主内部的协议组件，每个 Client 与一个 Server 保持 **1:1 的有状态连接**。Client 的职责包括：
- 发起初始化握手，协商协议版本和能力
- 发送请求（如列出工具、调用工具）
- 接收通知和响应

### Server（服务器）

MCP Server 是真正提供能力的一方。每个 Server 围绕一个特定领域（如文件系统、GitHub、数据库），对外暴露三种原语——**资源**、**工具**和**提示模板**（详见 5.3 节）。

### 传输层

MCP 支持两种主要传输方式：

| 传输方式 | 适用场景 | 特点 |
|---------|---------|------|
| **stdio** | 本地进程间通信 | 宿主以子进程方式启动 Server，通过标准输入/输出传递 JSON-RPC 消息。零网络开销，安全性由操作系统保证 |
| **Streamable HTTP** | 远程服务 | Server 暴露一个 HTTP 端点，Client 通过 HTTP POST 发送请求，Server 可通过 SSE（Server-Sent Events）推送流式响应。支持跨网络部署和多租户 |

在本地开发中，stdio 是最常见的选择——Claude Desktop 和 Claude Code 默认就是以子进程方式启动 MCP Server。

---

## 5.3 MCP 的三大原语

MCP Server 通过三种**原语**（Primitive）对外暴露能力。理解这三大原语是掌握 MCP 的关键。

### 5.3.1 Resources（资源）

**资源**是 MCP Server 向模型提供的**只读数据**，概念上类似 REST API 中的 GET 请求。

每个资源通过 URI 唯一标识，例如：
- `file:///Users/alice/report.pdf` — 本地文件
- `db://users/42` — 数据库中的一条记录
- `github://repos/anthropics/mcp/issues/1` — GitHub Issue

资源的核心特征：

1. **应用程序控制**：资源通常由宿主应用（而非模型）决定何时获取。例如，用户在 IDE 中打开一个文件，宿主自动将该文件作为资源注入上下文。
2. **URI 模板**：Server 可以声明 URI 模板（如 `db://users/{id}`），Client 根据模板动态构造 URI。
3. **MIME 类型**：资源携带 `mimeType` 字段（如 `text/plain`、`application/json`），帮助模型理解数据格式。

```json
{
  "uri": "note://notes/1",
  "name": "第一篇笔记",
  "mimeType": "text/plain",
  "description": "2025年3月的学习笔记"
}
```

### 5.3.2 Tools（工具）

**工具**是 MCP 中最核心的原语，让模型能够**执行操作、产生副作用**，概念上类似 REST 的 POST 请求。

工具与第 3 章介绍的 Function Calling 有着紧密的关系：MCP Server 暴露的 Tools 会被宿主**自动转换为 Function Calling 格式**注入 LLM 上下文。也就是说，对模型而言，MCP Tool 和普通的 Function Call 看起来完全一样——模型并不知道某个工具来自 MCP。

每个工具包含以下信息：

```json
{
  "name": "add_note",
  "description": "添加一条新的笔记",
  "inputSchema": {
    "type": "object",
    "properties": {
      "title": { "type": "string", "description": "笔记标题" },
      "content": { "type": "string", "description": "笔记内容" }
    },
    "required": ["title", "content"]
  }
}
```

关键设计原则：

- **模型控制**：工具的调用由模型自主决定（经用户确认），这与资源的"应用程序控制"形成对比。
- **JSON Schema 定义参数**：`inputSchema` 使用标准 JSON Schema，让模型能准确理解参数类型和约束。
- **安全性**：工具可能产生副作用（写文件、发消息、执行代码），因此宿主通常要求用户在工具执行前进行确认。

### 5.3.3 Prompts（提示模板）

**提示模板**是 MCP Server 预定义的、可复用的提示词结构，概念上类似函数——接收参数，返回格式化的消息序列。

```json
{
  "name": "summarize_notes",
  "description": "生成所有笔记的摘要",
  "arguments": [
    {
      "name": "style",
      "description": "摘要风格：brief（简短）或 detailed（详细）",
      "required": false
    }
  ]
}
```

提示模板由**用户控制**——通常通过 UI 中的斜杠命令（如 `/summarize_notes`）触发。返回的是一组 `messages`，可以包含文本、嵌入的资源引用等，直接作为对话上下文注入模型。

### 三大原语对比

| 维度 | Resources | Tools | Prompts |
|------|-----------|-------|---------|
| 类比 | GET 请求 | POST 请求 | 函数模板 |
| 控制方 | 应用程序 | 模型（经用户确认） | 用户 |
| 副作用 | 无 | 可能有 | 无 |
| 典型用途 | 提供数据上下文 | 执行操作 | 标准化工作流 |

---

## 5.4 MCP 通信流程

MCP 基于 **JSON-RPC 2.0** 协议通信。下面用时序图展示一次完整的交互流程：

```mermaid
sequenceDiagram
    participant 用户
    participant 宿主/LLM
    participant MCP_Client as MCP Client
    participant MCP_Server as MCP Server

    Note over MCP_Client, MCP_Server: 1. 初始化阶段
    MCP_Client->>MCP_Server: initialize(protocolVersion, capabilities)
    MCP_Server-->>MCP_Client: initialize 响应(serverInfo, capabilities)
    MCP_Client->>MCP_Server: initialized 通知

    Note over MCP_Client, MCP_Server: 2. 能力发现
    MCP_Client->>MCP_Server: tools/list
    MCP_Server-->>MCP_Client: 返回工具列表 [add_note, search_notes]
    MCP_Client->>MCP_Server: resources/list
    MCP_Server-->>MCP_Client: 返回资源列表 [note://notes/*]
    MCP_Client->>MCP_Server: prompts/list
    MCP_Server-->>MCP_Client: 返回提示模板列表 [summarize_notes]

    Note over 用户, MCP_Server: 3. 工具调用
    用户->>宿主/LLM: "帮我添加一条笔记"
    宿主/LLM->>宿主/LLM: 模型决定调用 add_note
    宿主/LLM->>MCP_Client: 执行 tools/call(add_note, {title, content})
    MCP_Client->>MCP_Server: tools/call 请求
    MCP_Server-->>MCP_Client: 返回结果
    MCP_Client-->>宿主/LLM: 工具执行结果
    宿主/LLM-->>用户: "已成功添加笔记"
```

### 初始化握手

初始化是第一步，也是强制步骤。Client 发送 `initialize` 请求，携带自己支持的协议版本和能力声明。Server 回复自己的信息和能力。握手完成后，Client 发送 `initialized` 通知，表示准备就绪。

初始化请求示例：

```json
{
  "jsonrpc": "2.0",
  "id": 1,
  "method": "initialize",
  "params": {
    "protocolVersion": "2025-03-26",
    "capabilities": { "roots": { "listChanged": true } },
    "clientInfo": { "name": "MyAgent", "version": "1.0.0" }
  }
}
```

### 能力发现

握手完成后，Client 通过 `tools/list`、`resources/list`、`prompts/list` 发现 Server 提供的所有能力。这些信息会被宿主转换为 LLM 上下文的一部分（例如 Function Calling 的工具定义）。

### 工具调用

当用户提出请求，LLM 根据上下文决定调用某个工具时，宿主通过 MCP Client 向 Server 发送 `tools/call`。Server 执行实际操作后返回结果，宿主将结果反馈给 LLM，LLM 据此生成最终回复。

### 采样（Sampling）

MCP 还支持一个高级功能——**采样**（`sampling/createMessage`）。这允许 Server **反向请求** LLM 生成内容。例如，一个代码审查 Server 可以请求模型分析一段代码后再返回审查结果。采样实现了 Agent 式的递归调用模式，但需要宿主明确授权。

---

## 5.5 实践：编写一个 MCP Server

理论讲完了，我们来动手实现一个**笔记管理 MCP Server**。这个 Server 将完整展示三大原语的用法。

### 5.5.1 环境准备

首先安装 MCP Python SDK：

```bash
pip install mcp
```

> MCP SDK 提供了高层装饰器 API（`FastMCP`），大大简化了 Server 的编写。

### 5.5.2 完整代码

以下是完整的笔记管理 Server（文件 `note_server.py`）：

```python
"""
笔记管理 MCP Server
====================
演示 MCP 的三大原语：Resources、Tools、Prompts。
使用内存字典存储笔记，提供添加、搜索、读取和摘要功能。
"""

from mcp.server.fastmcp import FastMCP

# ── 创建 MCP Server 实例 ──────────────────────────────
mcp = FastMCP(
    name="笔记管理服务器",
    version="1.0.0",
)

# ── 内存存储 ──────────────────────────────────────────
notes: dict[int, dict] = {}
next_id: int = 1


# ── Tools（工具）──────────────────────────────────────

@mcp.tool()
def add_note(title: str, content: str) -> str:
    """
    添加一条新的笔记。

    Args:
        title: 笔记标题
        content: 笔记正文内容
    """
    global next_id
    note_id = next_id
    notes[note_id] = {"id": note_id, "title": title, "content": content}
    next_id += 1
    return f"已添加笔记 #{note_id}：{title}"


@mcp.tool()
def search_notes(query: str) -> str:
    """
    搜索笔记。在标题和内容中查找包含关键词的笔记。

    Args:
        query: 搜索关键词
    """
    if not notes:
        return "当前没有任何笔记。"

    results = []
    for note in notes.values():
        if query in note["title"] or query in note["content"]:
            results.append(f"[#{note['id']}] {note['title']}")

    if not results:
        return f"未找到包含「{query}」的笔记。"
    return "搜索结果：\n" + "\n".join(results)


@mcp.tool()
def delete_note(note_id: int) -> str:
    """
    删除指定 ID 的笔记。

    Args:
        note_id: 要删除的笔记 ID
    """
    if note_id not in notes:
        return f"笔记 #{note_id} 不存在。"
    title = notes.pop(note_id)["title"]
    return f"已删除笔记 #{note_id}：{title}"


# ── Resources（资源）──────────────────────────────────

@mcp.resource("note://notes")
def list_all_notes() -> str:
    """返回所有笔记的列表概览。"""
    if not notes:
        return "当前没有任何笔记。"
    lines = [f"[#{n['id']}] {n['title']}" for n in notes.values()]
    return "\n".join(lines)


@mcp.resource("note://notes/{note_id}")
def get_note(note_id: int) -> str:
    """
    获取指定 ID 的笔记全文。

    Args:
        note_id: 笔记 ID
    """
    if note_id not in notes:
        return f"笔记 #{note_id} 不存在。"
    note = notes[note_id]
    return f"# {note['title']}\n\n{note['content']}"


# ── Prompts（提示模板）────────────────────────────────

@mcp.prompt()
def summarize_notes(style: str = "brief") -> str:
    """
    生成所有笔记的摘要提示。

    Args:
        style: 摘要风格，可选 brief（简短）或 detailed（详细）
    """
    if not notes:
        return "当前没有任何笔记可以总结。"

    notes_text = ""
    for note in notes.values():
        notes_text += f"## {note['title']}\n{note['content']}\n\n"

    if style == "detailed":
        instruction = "请对以下每条笔记进行详细总结，包括关键要点和可能的行动项："
    else:
        instruction = "请用一句话总结以下每条笔记的核心内容："

    return f"{instruction}\n\n{notes_text}"


@mcp.prompt()
def review_note(note_id: int) -> str:
    """
    生成笔记审查提示，帮助改进笔记质量。

    Args:
        note_id: 要审查的笔记 ID
    """
    if note_id not in notes:
        return f"笔记 #{note_id} 不存在。"
    note = notes[note_id]
    return (
        f"请审查以下笔记，从内容完整性、逻辑结构和语言表达三个方面给出改进建议：\n\n"
        f"# {note['title']}\n\n{note['content']}"
    )


# ── 启动服务器 ────────────────────────────────────────

if __name__ == "__main__":
    mcp.run()
```

### 5.5.3 代码解析

代码结构非常清晰，核心由 `FastMCP` 类的装饰器驱动：

- **`@mcp.tool()`**：将函数注册为 MCP 工具。SDK 自动从函数签名和 docstring 提取 `inputSchema` 和 `description`。
- **`@mcp.resource(uri_template)`**：将函数注册为资源，URI 中的 `{note_id}` 是路径参数。
- **`@mcp.prompt()`**：将函数注册为提示模板。
- **`mcp.run()`**：启动 Server，默认使用 stdio 传输。

整个 Server 不到 120 行，却完整覆盖了 MCP 的三大原语。这正是 MCP SDK 的设计目标——让 Server 编写尽可能简单。

### 5.5.4 配置和使用

要在 Claude Desktop 中使用这个 Server，编辑配置文件 `~/Library/Application Support/Claude/claude_desktop_config.json`：

```json
{
  "mcpServers": {
    "notes": {
      "command": "python3",
      "args": ["/absolute/path/to/note_server.py"]
    }
  }
}
```

在 Claude Code 中，可以在项目根目录创建 `.mcp.json`：

```json
{
  "mcpServers": {
    "notes": {
      "command": "python3",
      "args": ["code/ch05/note_server.py"]
    }
  }
}
```

配置完成后重启应用，MCP Client 会自动启动 Server 子进程、完成握手和能力发现。你可以直接对模型说"帮我添加一条笔记，标题是 MCP 学习心得"，模型就会调用 `add_note` 工具。

### 5.5.5 测试 Server

MCP 官方提供了 `mcp dev` 命令，可以启动一个交互式调试界面：

```bash
mcp dev note_server.py
```

这会在浏览器中打开 MCP Inspector，你可以手动测试每个工具、资源和提示模板，查看完整的 JSON-RPC 消息。这对开发调试非常有用。

---

## 5.6 MCP 生态

MCP 的价值不仅在于协议本身，更在于它催生的庞大生态。

### 5.6.1 官方和社区 MCP Server

截至 2025 年，MCP 生态已涵盖众多常见服务：

| 类别 | 代表性 Server | 功能 |
|------|-------------|------|
| 代码协作 | GitHub、GitLab | Issue 管理、PR 审查、代码搜索 |
| 通信 | Slack、Email | 发送消息、搜索历史记录 |
| 数据库 | PostgreSQL、SQLite | 查询数据、管理表结构 |
| 文件存储 | 文件系统、Google Drive | 读写文件、搜索文档 |
| 设计 | Figma | 获取设计稿信息 |
| 知识库 | Notion、Obsidian | 搜索和编辑笔记 |
| 浏览器 | Puppeteer、Playwright | 网页截图、自动化操作 |
| 搜索 | Brave Search、Exa | 网络搜索 |

### 5.6.2 MCP Registry

随着 Server 数量爆发式增长，**MCP Registry**（注册表）应运而生。它类似 npm 或 PyPI，提供统一的 MCP Server 发现、安装和版本管理服务。开发者可以将自己的 Server 发布到 Registry，用户通过简单的命令即可安装使用。

### 5.6.3 多语言 SDK

MCP SDK 已支持多种语言：

- **Python**：`pip install mcp`，提供 `FastMCP` 高层 API
- **TypeScript**：`npm install @modelcontextprotocol/sdk`
- **Java/Kotlin**：Spring AI 框架已集成 MCP 支持
- **C#**：.NET SDK 可用

这意味着无论你的后端技术栈是什么，都可以方便地编写 MCP Server。

### 5.6.4 安全模型

MCP 在设计上高度重视安全性：

1. **能力协商**：Server 在初始化阶段声明自己提供的能力，Client 也声明自己支持的能力，双方只在交集范围内交互。
2. **用户确认**：工具调用（尤其是有副作用的操作）通常需要用户在宿主 UI 中确认。
3. **进程隔离**：stdio 模式下，Server 运行在独立子进程中，宿主可以控制其生命周期和权限。
4. **OAuth 集成**：远程 MCP Server 支持标准的 OAuth 2.0 认证流程，用户无需将密码交给 AI 应用。

---

## 5.7 小结

本章介绍了 MCP（Model Context Protocol）的设计动机、架构和实践。核心要点如下：

1. **MCP 解决 M × N 问题**：通过标准化协议，将 AI 应用与工具集成的复杂度从 M × N 降为 M + N。
2. **三层架构**：Host（宿主）管理 Client，Client 与 Server 一对一连接，Server 提供实际能力。
3. **三大原语**：Resources（只读数据）、Tools（可执行操作）、Prompts（提示模板），分别服务于不同的交互模式。
4. **JSON-RPC 2.0 通信**：初始化握手 → 能力发现 → 请求/响应，支持 stdio 和 Streamable HTTP 两种传输方式。
5. **开发体验优秀**：借助 `FastMCP` SDK，不到 120 行 Python 即可编写一个功能完整的 MCP Server。

MCP 正在快速成为 AI Agent 与外部世界交互的标准协议。理解 MCP，不仅有助于你使用现有的 MCP 生态，更为你构建自己的 Agent 工具链打下坚实的基础。

> **拓展阅读**
> - MCP 官方规范：https://spec.modelcontextprotocol.io
> - MCP GitHub 仓库：https://github.com/modelcontextprotocol
> - MCP Python SDK 文档：https://github.com/modelcontextprotocol/python-sdk
