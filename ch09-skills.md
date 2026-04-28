# 第 9 章：Agent Skills——可复用的能力模块

> Tool 解决了"能做什么"，MCP 解决了"如何连接"，Skill 解决了"如何做好"。

前面的章节中，我们已经讨论了 Tool 和 MCP——Agent 如何获得操作世界的手脚。但一个尴尬的问题浮出水面：给 Agent 一把锤子，它就能盖房子吗？显然不能。盖房子需要的不只是工具，还有蓝图、工序、经验判断。在 Agent 的世界里，承载这些"高阶能力"的抽象，就是 **Skill**。

## 9.1 什么是 Agent Skill

### 问题的起源

考虑一个简单的场景：你让 Agent "帮我提交一个 Git commit"。这件事涉及多少步骤？

1. 运行 `git status` 查看变更文件
2. 运行 `git diff` 理解变更内容
3. 运行 `git log` 查看历史提交风格
4. 分析变更，撰写合适的 commit message
5. 选择性地 `git add` 相关文件（避免提交敏感文件）
6. 执行 `git commit`
7. 验证提交是否成功

这不是一个 Tool 调用——这是一整套**策略**。它包含领域知识（"不要提交 .env 文件"）、判断逻辑（"根据变更类型选择措辞"）、多步编排（"先 diff 再 add 再 commit"），以及错误处理（"pre-commit hook 失败怎么办"）。

这就是 Skill 要解决的问题：**将包含策略、知识和多步流程的复合能力，封装为可复用的模块**。

### Skill 的正式定义

**Skill（技能）是封装了特定领域知识和行为逻辑的可复用能力模块。** 它不是一个函数调用，而是一段"教会 Agent 如何做好某件事"的完整指令集。

一个 Skill 通常包含：
- **触发条件**：什么时候该使用这个能力
- **执行策略**：分几步做、每步怎么做
- **领域知识**：这个领域的最佳实践和注意事项
- **工具编排**：需要调用哪些工具、以什么顺序

### 人类技能的类比

人类的技能也是模块化的。"开车"这个技能包含了方向盘操作（工具使用）、交通规则（领域知识）、路况判断（策略）、紧急制动（错误处理）。你不需要每次开车都从头学起——技能一旦习得，就可以在不同场景下复用。

Agent Skill 的设计哲学与此一致：**一次定义，处处复用**。

### Skill 与 Tool 的本质区别

| 维度 | Tool（工具） | Skill（技能） |
|------|-------------|--------------|
| 粒度 | 原子操作 | 复合流程 |
| 内容 | 一个函数签名 + 实现 | 策略 + 知识 + 工具编排 |
| 智能程度 | 无判断逻辑 | 包含条件分支和决策 |
| 示例 | `read_file(path)` | "进行代码审查" |
| 类比 | 锤子 | 木工手艺 |

Tool 是手中的锤子，Skill 是脑中的木工手艺。Agent 需要两者兼备。

## 9.2 Skill 的设计哲学

### Skill 的内部结构

一个完整的 Skill 由四个核心部分组成：

```mermaid
graph TB
    subgraph Skill["Skill：复合能力模块"]
        direction TB
        T["触发条件 Trigger"]
        P["提示模板 Prompt Template"]
        TS["工具集 Tool Set"]
        C["上下文注入 Context"]
    end

    U["用户请求"] --> T
    T -->|匹配成功| P
    P --> E["Agent 执行引擎"]
    TS --> E
    C --> E
    E --> R["执行结果"]

    style Skill fill:#f0f4ff,stroke:#4a6fa5,stroke-width:2px
    style T fill:#ffe0b2,stroke:#e65100
    style P fill:#c8e6c9,stroke:#2e7d32
    style TS fill:#bbdefb,stroke:#1565c0
    style C fill:#f3e5f5,stroke:#6a1b9a
```

- **触发条件（Trigger）**：定义何时激活这个 Skill。可以是显式的 slash 命令（`/commit`），也可以是基于用户意图的隐式匹配（提到"PDF"就触发 PDF Skill）。
- **提示模板（Prompt Template）**：Skill 的核心——一段精心编写的指令，教 Agent 如何一步步完成任务。这是 Skill 的"灵魂"。
- **工具集（Tool Set）**：Skill 执行过程中可以调用的工具列表。限定工具范围既是安全措施，也帮助 Agent 聚焦。
- **上下文注入（Context）**：Skill 运行时需要的背景信息，如项目结构、用户偏好、相关文件内容等。

### Skill 在 Agent 能力栈中的位置

```mermaid
graph TB
    U["用户请求"] --> A["Agent（LLM 大脑）"]
    A --> S["Skills（复合能力层）"]
    A --> M["Memory（记忆层）"]
    S --> MCP["MCP Servers（协议层）"]
    S --> BT["内置 Tools"]
    MCP --> T["Tools（原子操作层）"]

    style U fill:#fff3e0,stroke:#e65100
    style A fill:#e3f2fd,stroke:#1565c0,stroke-width:3px
    style S fill:#e8f5e9,stroke:#2e7d32,stroke-width:2px
    style M fill:#fce4ec,stroke:#c62828
    style MCP fill:#f3e5f5,stroke:#6a1b9a
    style BT fill:#e0f2f1,stroke:#00695c
    style T fill:#efebe9,stroke:#4e342e
```

注意 Skill 所处的层次：它在 Agent 大脑之下、Tools 之上。Skill 不直接操作世界——它**指导 Agent 如何调用 Tools 来操作世界**。这个中间层的存在，让 Agent 的能力可以被工程化地组织和扩展。

## 9.3 Claude Code 的 Skill 体系

Claude Code 是目前 Skill 系统设计最成熟的 AI Agent 之一。让我们深入研究它的实现。

### 内置 Skill 一览

| Skill 名 | 触发方式 | 功能 | 使用的工具 |
|-----------|---------|------|-----------|
| `commit` | `/commit` | 分析变更、撰写 message、智能提交 | Git CLI |
| `pdf` | `/pdf` 或提到 PDF 相关操作 | 读取、创建、合并、拆分 PDF | 文件读写、外部库 |
| `xlsx` | `/xlsx` 或提到表格/Excel | 读取和编辑 Excel 文件 | openpyxl |
| `docx` | `/docx` 或提到 Word 文档 | 创建和编辑 Word 文档 | python-docx |
| `pptx` | `/pptx` 或提到幻灯片 | 创建 PowerPoint 演示文稿 | python-pptx |
| `schedule` | `/schedule` | 创建定时执行的远程 Agent | Cron 系统 |
| `review-pr` | `/review-pr` 加 PR 编号 | 深度代码审查 | GitHub API、代码分析 |
| `claude-api` | 检测到 `anthropic` 导入 | 帮助编写 Claude API 代码 | 代码生成 |
| `skill-creator` | 用户要创建新 Skill | 引导创建自定义 Skill | 文件写入 |
| `simplify` | `/simplify` | 审查并简化已修改的代码 | Read、Edit |

### Skill 的触发机制

Skill 的触发分为两种模式：

**显式触发**——用户直接输入 slash 命令：

```
用户：/commit
```

这是最直接的方式，用户明确知道自己要调用哪个 Skill。

**隐式触发**——Agent 根据用户意图自动匹配：

```
用户：帮我把这个报告转成 PDF
Agent：（检测到 "PDF" 关键词，自动加载 pdf Skill）
```

隐式触发的背后是一段 **trigger description**（触发描述），Skill 的作者需要精心编写这段描述，让 Agent 能准确判断何时该激活这个 Skill。例如 `pdf` Skill 的触发描述是：

> "Use this skill whenever the user wants to do anything with PDF files. This includes reading or extracting text/tables from PDFs, combining or merging multiple PDFs..."

描述越精确，误触发和漏触发就越少。这是 Skill 设计中的关键细节。

### Skill 的执行流程

当一个 Skill 被触发时，系统执行以下流程：

```mermaid
sequenceDiagram
    participant U as 用户
    participant A as Agent 主循环
    participant SM as Skill 管理器
    participant S as Skill 模块
    participant T as Tools

    U->>A: "帮我提交代码"
    A->>SM: 意图匹配
    SM->>SM: 扫描所有 Skill 的触发条件
    SM->>S: 加载 commit Skill
    S-->>A: 注入 Prompt Template 到上下文
    A->>T: 调用 git status
    T-->>A: 返回变更列表
    A->>T: 调用 git diff
    T-->>A: 返回变更详情
    A->>A: 分析变更，撰写 commit message
    A->>T: 调用 git add + git commit
    T-->>A: 提交成功
    A->>U: 报告提交结果
```

关键点在第 4 步：Skill 的 prompt template 被**注入到对话上下文**中。从这一刻起，Agent 就"习得"了这个 Skill 所包含的全部策略和知识。它不需要额外的代码逻辑——**Skill 本质上是通过 prompt engineering 来赋予 Agent 能力的**。

这是一个深刻的洞察：在 LLM Agent 的世界里，能力可以用自然语言来编程。

## 9.4 Skill vs Tool vs MCP Server

三者容易混淆，这里做一个系统性的对比：

| 维度 | Tool | MCP Server | Skill |
|------|------|------------|-------|
| **抽象层次** | 原子操作 | 协议封装的工具集 | 复合能力模块 |
| **包含内容** | 一个函数签名和实现 | 多个工具 + 资源 + 提示 | 策略 + 知识 + 工具编排 |
| **调用方式** | Function Calling | MCP 协议 | Slash 命令 / 意图匹配 |
| **智能含量** | 零（纯执行） | 低（协议路由） | 高（决策 + 判断） |
| **状态** | 无状态 | 可有状态（会话级） | 包含执行策略（无持久状态） |
| **谁来编排** | Agent 自行决定 | Agent 自行决定 | Skill 模板指导 Agent |
| **可复用性** | 跨 Agent 复用 | 跨 Agent 复用 | 跨场景复用 |
| **实现语言** | 编程语言 | 编程语言 + MCP 协议 | 自然语言（Markdown） |
| **示例** | `read_file()` | GitHub MCP Server | `/commit` |

一句话总结各自的核心价值：
- **Tool**："我能做这个操作。"
- **MCP Server**："我能连接那个系统。"
- **Skill**："我知道怎么把这件事做好。"

## 9.5 实践：开发自定义 Skill

### Skill 文件的结构

在 Claude Code 中，自定义 Skill 以 Markdown 文件的形式存在。一个典型的 Skill 文件结构如下：

```markdown
---
name: code-review
description: 对代码进行深度审查，发现潜在问题并提出改进建议
trigger: 当用户请求代码审查、review、检查代码质量时触发
tools: [Read, Grep, Glob, Bash]
---

## 代码审查流程

### 第一步：确认审查范围
- 如果用户指定了文件，审查指定文件
- 如果用户指定了 PR，通过 `gh pr diff` 获取变更
- 如果都没指定，审查最近的 git 变更

### 第二步：逐文件审查
对每个文件检查以下维度：
1. **正确性**：逻辑是否正确，边界条件是否处理
2. **安全性**：是否有注入、泄露、权限问题
3. **性能**：是否有明显的性能瓶颈
4. **可读性**：命名是否清晰，结构是否合理
5. **测试覆盖**：关键路径是否有测试

### 第三步：输出审查报告
使用以下格式输出：
- 🔴 严重问题（必须修复）
- 🟡 建议改进（推荐修复）
- 🟢 亮点（写得好的地方也要说）

### 注意事项
- 不要只挑毛病，也要肯定好的设计
- 给出具体的修改建议，不要只说"这里有问题"
- 考虑项目的整体架构，不要孤立地审查
```

注意 YAML front matter 中的四个字段：`name`、`description`、`trigger`、`tools`——它们对应了我们在 9.2 节讨论的 Skill 四要素。

### 创建 Skill 的步骤

**方式一：使用 `/skill-creator`**

在 Claude Code 中输入 `/skill-creator`，系统会引导你完成 Skill 的创建，包括定义名称、触发条件、编写模板等。这是最简单的方式。

**方式二：手动创建**

将 Skill 的 Markdown 文件放到项目的 `.claude/skills/` 目录下即可。Agent 会自动发现并加载。

### 用代码理解 Skill 系统

为了深入理解 Skill 的运行机制，我们用 Python 实现一个简化版的 Skill 框架。完整代码见 `code/ch09/skill_framework.py`：

```python
from dataclasses import dataclass, field

@dataclass
class Skill:
    """Skill 基类：一个可复用的能力模块"""
    name: str
    description: str
    trigger: str
    tools: list[str] = field(default_factory=list)
    prompt_template: str = ""

class SkillRegistry:
    """Skill 注册中心：管理所有已注册的 Skill"""

    def __init__(self):
        self._skills: dict[str, Skill] = {}

    def register(self, skill: Skill):
        self._skills[skill.name] = skill

    def match(self, user_input: str) -> Skill | None:
        # 显式触发：检查 slash 命令
        if user_input.startswith("/"):
            cmd = user_input.split()[0][1:]
            if cmd in self._skills:
                return self._skills[cmd]

        # 隐式触发：基于关键词匹配
        for skill in self._skills.values():
            keywords = skill.trigger.lower().split("、")
            if any(kw.strip() in user_input.lower() for kw in keywords):
                return skill

        return None
```

这段代码展示了 Skill 系统最核心的两个机制：**注册**和**触发匹配**。真实系统中，隐式触发会使用 LLM 来做语义理解，而非简单的关键词匹配——但骨架逻辑是一致的。

完整的框架还包含 `SkillExecutor`（执行引擎）和一个端到端的运行示例，读者可以直接运行体验。

## 9.6 Skill 编排与组合

单个 Skill 解决单个问题，但真实的工作流往往需要多个 Skill 协同。

### 复合 Skill

一个高级 Skill 可以在内部编排多个子 Skill。例如，一个 "release" Skill 的工作流程：

```mermaid
graph LR
    R["release Skill"] --> A["运行测试"]
    A --> B["commit Skill"]
    B --> C["创建 PR"]
    C --> D["review-pr Skill"]
    D --> E["合并并打标签"]

    style R fill:#e8f5e9,stroke:#2e7d32,stroke-width:2px
    style B fill:#fff3e0,stroke:#e65100
    style D fill:#fff3e0,stroke:#e65100
```

在 prompt template 中，这种编排可以用自然语言来描述：

```markdown
## Release 流程

1. 运行 `pytest` 确认所有测试通过
2. 使用 commit Skill 的策略提交所有变更
3. 通过 `gh pr create` 创建 Pull Request
4. 按照 review-pr Skill 的标准进行自查
5. 如果一切正常，合并 PR 并创建版本标签
```

Agent 读到这些指令后，会自然地按照流程执行，在需要时调用相应的子 Skill 的策略。这种"自然语言编排"是 Skill 系统的一个独特优势——不需要写编排代码，用人话就能描述复杂工作流。

### Skill 之间的依赖关系

设计 Skill 组合时，需要注意依赖关系的管理：

| 模式 | 说明 | 示例 |
|------|------|------|
| 顺序依赖 | B 必须在 A 之后执行 | 先 commit 再 push |
| 条件依赖 | 根据 A 的结果决定是否执行 B | 测试通过才部署 |
| 并行独立 | A 和 B 可以同时执行 | lint 检查和类型检查 |

## 9.7 Skill 设计最佳实践

从大量 Skill 的设计经验中，我们总结出以下原则：

### 原则一：单一职责

一个 Skill 做好一件事。不要把"代码审查"和"自动修复"放在一个 Skill 里——前者是分析，后者是行动，拆成两个 Skill 更灵活。

```
✗ review-and-fix    → 职责不清，难以复用
✓ code-review       → 只负责审查和报告
✓ auto-fix          → 只负责根据审查结果修复
```

### 原则二：触发条件要精确

触发描述决定了 Skill 被正确调用的概率。好的触发描述应该：

- **明确列出触发场景**：不说"处理文档"，说"创建、编辑、读取 Word 文档"
- **排除不适用的场景**：`claude-api` Skill 的触发条件特别注明"当代码导入 openai 时不要触发"
- **使用用户的语言**：如果用户可能说"表格"而非"Excel"，触发描述里两个词都要有

### 原则三：渐进式输出

让用户看到 Skill 的执行进度，而非只看到最终结果。好的 Skill 会在模板中指示 Agent 分阶段汇报：

```markdown
## 执行流程
1. 分析变更文件（告诉用户发现了哪些文件变更）
2. 逐个审查（每审查完一个文件就报告发现）
3. 生成总结报告
```

### 原则四：完善的边界情况处理

Skill 模板应该预见可能的异常情况并给出处理策略：

```markdown
## 异常处理
- 如果没有检测到变更文件：提示用户"暂无可提交的变更"
- 如果 pre-commit hook 失败：分析错误原因，修复后重新提交
- 如果发现 .env 文件在变更中：警告用户，不要提交敏感文件
```

### 原则五：可测试

好的 Skill 应该在不同场景下都能稳定工作。编写 Skill 后，至少用以下场景测试：
- 正常输入
- 边界情况（空输入、超大输入）
- 错误情况（文件不存在、权限不足）
- 中断恢复（执行到一半用户取消了怎么办）

## 9.8 小结

本章我们深入探讨了 Skill 这一关键抽象。让我们回顾核心观点：

**Skill 是 Agent 能力工程化的桥梁。** 它弥合了"有工具"和"会做事"之间的鸿沟。一个拥有 100 个 Tool 但没有 Skill 的 Agent，就像一个拥有满柜工具但没有手艺的人——空有装备，无法产出。

**Skill 的本质是用自然语言编写的程序。** 这是 LLM 时代的独特范式：我们不用代码来编排 Agent 的行为，而是用精心设计的 prompt template。Skill 文件就是一种新型的"源代码"——它的"编译器"是 LLM，"运行时"是 Agent 框架。

**Skill 系统的三个层次**值得记住：

```
Skill = 触发条件 + 提示模板 + 工具集 + 上下文
        (何时做)   (怎么做)   (用什么)  (知道什么)
```

回到本章开头的等式：Tool 解决了"能做什么"，MCP 解决了"如何连接"，**Skill 解决了"如何做好"**。三者共同构成了 Agent 的完整能力栈。在下一章中，我们将进入**代码 Agent 实战**——以 Claude Code 为案例，看看这些概念如何在一个真实的 Agent 产品中融会贯通。

---

**本章要点回顾**

- Skill 是封装了策略、知识和工具编排的可复用能力模块
- Skill 与 Tool 的本质区别：Tool 是原子操作，Skill 是复合能力
- Skill 的四要素：触发条件、提示模板、工具集、上下文注入
- Skill 在 Agent 架构中位于 LLM 大脑与 Tool 层之间
- Skill 的触发分为显式（slash 命令）和隐式（意图匹配）
- Skill 可以组合编排，构建复杂工作流
- 设计 Skill 的核心原则：单一职责、精确触发、渐进输出、完善异常处理
