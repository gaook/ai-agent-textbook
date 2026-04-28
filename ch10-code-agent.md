# 第 10 章：代码 Agent 实战

> "最好的测试场不是实验室，而是战场。代码世界恰好是 Agent 最严酷也最诚实的战场——每一行输出都必须经受编译器和测试的审判。"

前九章我们从原理到框架，逐步构建了对 AI Agent 的系统认知。现在是时候看看这一切在真实世界中如何汇聚成一个完整的产品了。本章以 **Claude Code**——Anthropic 推出的命令行代码 Agent——为核心案例，深入剖析代码 Agent 的架构设计、权限模型、扩展机制与实战工作流。

---

## 10.1 代码 Agent 的兴起

### 10.1.1 2025：代码 Agent 元年

2025 年，代码 Agent 从"有趣的 demo"迅速演变为开发者的日常工具。几个标志性产品定义了这一赛道：

| 产品 | 形态 | 核心特点 |
|------|------|----------|
| **Claude Code** | 命令行 Agent | 终端原生，工具调用透明，深度 Git 集成 |
| **GitHub Copilot Agent** | 云端异步 Agent | 在 GitHub Actions 中运行，直接提交 PR |
| **Cursor** | IDE Agent | 编辑器深度集成，所见即所得 |
| **Codex CLI** | 命令行 Agent | OpenAI 生态，沙箱执行 |

这些产品的形态各异，但共享一个核心理念：**让 LLM 不只是建议代码，而是直接编写、运行、测试、提交代码**。

### 10.1.2 为什么代码是 Agent 的最佳试验场

在所有 Agent 应用场景中，代码开发具有三个独特优势，使它成为检验 Agent 能力的"试金石"：

**反馈信号明确。** 代码要么能运行，要么不能；测试要么通过，要么失败。相比于"帮我写一篇营销文案"这种主观任务，代码任务的成功标准是客观的。这意味着 Agent 可以进入一个**自我修正循环**——写代码、运行、看报错、修复、再运行——直到问题解决。

**工具生态丰富。** 开发者的工作环境天然就是一个工具集合：终端、编辑器、文件系统、包管理器、版本控制、CI/CD。这些工具都有明确的输入输出接口，非常适合被 Agent 调用。

**任务可分解。** 软件工程的任务天然具有层次结构：一个功能需求可以拆解为多个文件的修改，每个文件的修改可以拆解为具体的编辑操作。这与 Agent 的"规划→执行→验证"工作模式高度契合。

```mermaid
graph TB
    A[代码 Agent 的优势闭环] --> B[明确的反馈信号]
    A --> C[丰富的工具生态]
    A --> D[天然可分解的任务]
    B --> E[自我修正循环]
    C --> F[精确的工具调用]
    D --> G[规划与分步执行]
    E --> H[任务成功率持续提升]
    F --> H
    G --> H

    style A fill:#e1f5fe
    style H fill:#c8e6c9
```

---

## 10.2 Claude Code 架构深度剖析

Claude Code 是一个运行在终端中的 Agent。用户在命令行中用自然语言描述需求，Claude Code 通过调用一系列工具来理解代码库、修改文件、运行命令，最终完成任务。让我们拆解它的完整架构。

### 10.2.1 整体架构

```mermaid
flowchart TB
    User[用户输入] --> Core[核心 Agent 循环]

    subgraph Engine[LLM 引擎]
        Opus[Claude Opus]
        Sonnet[Claude Sonnet]
    end

    subgraph Tools[工具集]
        Read[Read 读文件]
        Edit[Edit 编辑文件]
        Write[Write 写文件]
        Bash[Bash 执行命令]
        GrepTool[Grep 内容搜索]
        GlobTool[Glob 文件搜索]
        SubAgent[Agent 子进程]
    end

    subgraph Memory[记忆系统]
        ClaudeMD[CLAUDE.md 项目指令]
        UserMem[用户记忆]
        ProjectMem[项目记忆]
    end

    subgraph Extension[扩展层]
        MCP[MCP 服务器]
        Skills[Skill 系统]
        Hooks[Hooks 事件钩子]
    end

    subgraph Safety[安全层]
        Perm[权限管理]
        Sandbox[沙箱执行]
    end

    Core --> Engine
    Core --> Tools
    Core --> Memory
    Core --> Extension
    Core --> Safety

    Tools --> Result[工具执行结果]
    Result --> Core

    style Core fill:#fff3e0
    style Engine fill:#e1f5fe
    style Tools fill:#e8f5e9
    style Memory fill:#f3e5f5
    style Extension fill:#fce4ec
    style Safety fill:#fff9c4
```

这张图清楚地展示了 Claude Code 的六大组成部分。核心 Agent 循环（即我们在第 3 章学过的 ReAct 循环）是中枢，它根据用户输入和工具返回结果，不断调用 LLM 进行推理，再选择工具执行操作。

### 10.2.2 工具集详解

Claude Code 的工具设计体现了一个重要原则：**每个工具做一件事，做到极致**。这与 Unix 哲学一脉相承。

| 工具 | 功能 | 设计要点 |
|------|------|----------|
| **Read** | 读取文件内容 | 支持图片（多模态输入）、PDF、Jupyter Notebook；支持指定行范围，避免大文件撑爆上下文 |
| **Edit** | 精确编辑文件 | 基于字符串匹配替换（非全量重写），只传输差异部分，高效且安全 |
| **Write** | 创建/重写文件 | 仅用于新建文件或完全重写，要求先 Read 再 Write 防止覆盖 |
| **Bash** | 执行 shell 命令 | 支持超时控制、后台运行；工作目录在调用间持久化 |
| **Grep** | 内容搜索 | 基于 ripgrep，支持正则表达式、文件类型过滤、上下文行数 |
| **Glob** | 文件名搜索 | 模式匹配查找文件，按修改时间排序 |
| **Agent** | 启动子进程 Agent | 独立上下文，可并行运行，用于复杂任务的分而治之 |

值得注意的是 **Edit 与 Write 的分工**。Edit 工具采用"精确字符串替换"策略——你告诉它"把这段旧文本替换成这段新文本"，它只修改匹配的部分，文件的其余内容完全不动。这比"重写整个文件"安全得多：

```python
# Edit 工具的调用方式（概念示意）
edit(
    file_path="/src/config.py",
    old_string='DEFAULT_TIMEOUT = 30',
    new_string='DEFAULT_TIMEOUT = 60'
)
```

只改一行，其余几百行代码纹丝不动。这种设计大幅降低了 Agent 误操作的风险。

### 10.2.3 记忆系统：CLAUDE.md

每个项目的根目录下可以放置一个 `CLAUDE.md` 文件，作为 Agent 的"项目手册"。Claude Code 在启动时会自动读取它，将其内容作为系统指令的一部分。这个文件通常包含：

- 项目的构建与运行方式
- 目录结构说明
- 编码规范与约定
- 特殊注意事项

`CLAUDE.md` 本质上是一种**持久化的上下文注入**机制。它解决了一个实际问题：每次启动新的对话，Agent 都会"失忆"，但项目的规则不会变。把规则写在文件里，Agent 每次都能读到，就像新员工入职时发的手册。

---

## 10.3 权限模型

### 10.3.1 为什么 Agent 需要权限控制

一个能执行 shell 命令的 Agent，理论上可以做任何事——包括删除文件、推送恶意代码、泄露敏感信息。这不是杞人忧天：LLM 可能因为幻觉执行错误的命令，也可能因为提示注入攻击（比如恶意仓库中的注释）被诱导执行危险操作。

因此，权限控制不是"锦上添花"，而是**底线要求**。

### 10.3.2 三层权限模型

Claude Code 采用三层权限设计：

```mermaid
graph TB
    subgraph 自动允许["自动允许（无需确认）"]
        R1[Read 读取文件]
        R2[Grep 搜索内容]
        R3[Glob 查找文件]
    end

    subgraph 需要确认["需要确认（逐次或会话级）"]
        W1[Edit / Write 修改文件]
        W2[Bash 执行命令]
        W3[Agent 启动子进程]
    end

    subgraph 始终阻止["始终阻止"]
        D1["curl | bash 等管道执行"]
        D2["操作敏感文件 .env, credentials"]
        D3["git push --force 到主分支"]
    end

    style 自动允许 fill:#c8e6c9
    style 需要确认 fill:#fff9c4
    style 始终阻止 fill:#ffcdd2
```

**自动允许** 的操作都是只读的——读文件、搜索内容、查找文件名。它们不会改变系统状态，因此可以放心地让 Agent 自主执行。

**需要确认** 的操作会改变文件系统或执行外部命令。用户可以逐次确认（每次都问），也可以在会话级别授权（"本次会话中允许编辑 Python 文件"）。

**始终阻止** 的操作是硬性红线，即使用户显式请求，Agent 也会拒绝或发出强烈警告。比如 `git push --force` 到 main 分支——这种操作的破坏性太大，Agent 不应该轻易执行。

### 10.3.3 权限配置

用户可以通过配置文件自定义权限规则。例如，在团队项目中，你可能希望：

```jsonc
// .claude/settings.json 概念示意
{
  "permissions": {
    "allow": [
      "Edit(*.py)",           # 允许编辑 Python 文件
      "Bash(npm test)",       # 允许运行测试
      "Bash(git status)"     # 允许查看 git 状态
    ],
    "deny": [
      "Bash(rm -rf *)",      # 禁止危险删除
      "Write(.env)"          # 禁止写入环境变量文件
    ]
  }
}
```

这种声明式的权限配置，让团队可以在项目级别统一安全策略——就像 `.eslintrc` 统一代码风格一样。

---

## 10.4 Hooks：事件驱动的扩展

### 10.4.1 什么是 Hooks

Hooks 是 Claude Code 的事件驱动扩展机制：在特定事件发生时，自动执行用户预定义的 shell 命令。如果说工具是 Agent 的"手"，那么 Hooks 就是"肌肉记忆"——不需要 Agent 主动思考，在特定条件下自动触发。

### 10.4.2 Hook 事件类型

| 事件 | 触发时机 | 典型用途 |
|------|----------|----------|
| `PreToolUse` | 工具调用前 | 参数校验、安全检查 |
| `PostToolUse` | 工具调用后 | 自动格式化、日志记录 |
| `PreCommit` | 提交代码前 | 运行 lint、类型检查 |
| `Notification` | Agent 发出通知时 | 转发到 Slack、记录日志 |

### 10.4.3 实际应用示例

一个常见的需求：每次 Agent 编辑 Python 文件后，自动运行 `black` 格式化工具。

```json
{
  "hooks": {
    "PostToolUse": [
      {
        "matcher": "Edit",
        "command": "black --quiet $CLAUDE_FILE_PATH",
        "description": "自动格式化 Python 文件"
      }
    ]
  }
}
```

再比如，在每次 Bash 工具执行前，记录命令日志用于审计：

```json
{
  "hooks": {
    "PreToolUse": [
      {
        "matcher": "Bash",
        "command": "echo \"$(date): $CLAUDE_BASH_COMMAND\" >> /var/log/claude-audit.log",
        "description": "记录所有 shell 命令用于审计"
      }
    ]
  }
}
```

Hooks 的强大之处在于它把 Agent 嵌入了现有的开发工作流，而不是要求开发者改变工作流来适应 Agent。

---

## 10.5 子进程 Agent

### 10.5.1 为什么需要子进程

当主 Agent 面对一个复杂任务时，它的上下文窗口可能不够用，或者任务的不同部分之间相互独立，可以并行处理。这时，主 Agent 可以启动**子进程 Agent**——一个拥有独立上下文的"分身"。

这就像项目经理把任务分配给不同的工程师：每个人独立工作，最终汇总结果。

### 10.5.2 子进程类型

```mermaid
graph LR
    Main[主 Agent] --> |"探索型任务"| Explore[Explore Agent]
    Main --> |"制定计划"| Plan[Plan Agent]
    Main --> |"通用任务"| General[通用 Agent]
    Main --> |"独立开发"| Isolated[隔离 Agent]

    Explore --> |只读工具| Result1[分析报告]
    Plan --> |只读工具| Result2[实施计划]
    General --> |完整工具| Result3[执行结果]
    Isolated --> |独立 worktree| Result4[代码变更]

    style Main fill:#e1f5fe
    style Explore fill:#e8f5e9
    style Plan fill:#fff3e0
    style General fill:#f3e5f5
    style Isolated fill:#fce4ec
```

- **Explore Agent**：只有只读工具（Read、Grep、Glob），专门用于分析和探索代码库，不会产生任何修改。
- **Plan Agent**：同样只有只读工具，但专注于制定实施计划，输出结构化的步骤。
- **通用 Agent**：拥有完整工具集，可以执行任何操作。
- **隔离 Agent**：在独立的 Git worktree 中工作，修改不会影响主工作区。适合探索性的重构——如果效果不好，直接丢弃 worktree 即可。

### 10.5.3 并行 Agent

子进程 Agent 最令人兴奋的能力是**并行执行**。假设你需要重构一个项目的三个独立模块，主 Agent 可以同时启动三个子进程 Agent，每个负责一个模块。三个 Agent 并行工作，总耗时约等于最慢的那个，而非三者之和。

```
主 Agent: "我需要重构 auth、payment、notification 三个模块"
  ├── 子 Agent 1 → 重构 auth 模块      ─┐
  ├── 子 Agent 2 → 重构 payment 模块    ├── 并行执行
  └── 子 Agent 3 → 重构 notification 模块─┘
主 Agent: 收集三个子 Agent 的结果，整合并验证
```

这种模式在处理大规模代码修改时尤其有用，它本质上是将第 3 章介绍的 ReAct 循环从"单线程"升级为"多线程"。

---

## 10.6 实战：用 Claude Code 完成端到端开发

让我们通过一个完整的真实场景，看看代码 Agent 如何在实际开发中工作。

### 任务背景

假设你维护一个 Python CLI 工具 `datactl`，它目前只支持表格格式输出。产品经理提了一个需求：**添加 JSON 输出格式支持**，让用户可以通过 `--format json` 参数获取机器可读的输出。

### 第一步：描述需求

你在终端中启动 Claude Code，用自然语言描述需求：

```
> 给 datactl 添加 JSON 输出格式支持。用户应该可以通过 --format json 参数
  获取 JSON 输出。默认行为保持不变（表格格式）。请先分析现有代码再动手。
```

### 第二步：Agent 分析现有代码

Claude Code 首先进入"探索"阶段。它不会直接开始写代码，而是先理解现有代码库的结构：

```
Claude Code 的思考过程：

1. 用 Glob 工具查找项目结构
   → glob("**/*.py")
   → 找到 src/cli.py, src/formatter.py, src/models.py, tests/...

2. 用 Read 工具阅读核心文件
   → read("src/cli.py")       # 理解命令行参数解析
   → read("src/formatter.py") # 理解当前的格式化逻辑

3. 用 Grep 工具搜索关键模式
   → grep("argparse|click|typer")  # 确认使用哪个 CLI 框架
   → grep("format|output")         # 找到已有的格式化相关代码
```

经过分析，Agent 了解到：项目使用 `click` 框架处理命令行参数，`formatter.py` 中有一个 `TableFormatter` 类负责输出格式化。

### 第三步：制定实施方案

Agent 在内部制定了实施计划（类似于第 3 章讲的 Thought 阶段）：

```
实施计划：
1. 在 src/formatter.py 中添加 JsonFormatter 类
2. 在 src/cli.py 中添加 --format 参数
3. 修改输出逻辑，根据参数选择 formatter
4. 添加测试
5. 运行测试确保通过
```

### 第四步：修改代码

Agent 开始使用 Edit 工具进行精确修改。注意它是在已有文件中定点编辑，而不是重写整个文件：

```python
# Agent 调用 Edit 工具，在 formatter.py 的 TableFormatter 类后面添加新类

# --- 新增 JsonFormatter ---
import json

class JsonFormatter:
    """将数据格式化为 JSON 输出。"""

    def format(self, data: list[dict]) -> str:
        return json.dumps(data, ensure_ascii=False, indent=2)
```

接着修改 `cli.py`，添加命令行参数：

```python
# Agent 调用 Edit 工具，修改 click 命令定义
@click.command()
@click.option("--format", "output_format",
              type=click.Choice(["table", "json"]),
              default="table",
              help="输出格式：table（默认）或 json")
def main(output_format):
    ...
    formatter = (JsonFormatter() if output_format == "json"
                 else TableFormatter())
    click.echo(formatter.format(results))
```

### 第五步：运行测试

Agent 用 Bash 工具运行测试：

```bash
$ python -m pytest tests/ -v
```

```
tests/test_cli.py::test_default_output PASSED
tests/test_cli.py::test_json_output FAILED

FAILED tests/test_cli.py::test_json_output - AssertionError:
  Expected valid JSON but got empty string
```

测试失败了！`test_json_output` 是已有的占位测试，但实际的 import 路径不对。

### 第六步：修复问题

这正是代码 Agent 的闪光时刻——它看到了错误信息，自主进入修复循环：

```
Claude Code 的思考过程：

1. Read 测试文件，理解断言逻辑
2. 发现问题：测试中 import 的是旧路径 from src.formatter import JsonFormatter
   但新类还没有在 __init__.py 中导出
3. 用 Edit 修复 src/__init__.py 的导出列表
4. 再次运行测试
```

```bash
$ python -m pytest tests/ -v
```

```
tests/test_cli.py::test_default_output PASSED
tests/test_cli.py::test_json_output PASSED
tests/test_formatter.py::test_table_format PASSED
tests/test_formatter.py::test_json_format PASSED

4 passed in 0.52s
```

全部通过。

### 第七步：提交代码并创建 PR

用户确认修改无误后，让 Agent 提交：

```
> 提交这些修改，然后创建一个 PR

Claude Code 执行：
1. git add src/formatter.py src/cli.py src/__init__.py
2. git commit -m "feat: 添加 JSON 输出格式支持

   - 新增 JsonFormatter 类
   - CLI 添加 --format 参数（table/json）
   - 默认行为不变

   Co-Authored-By: Claude Opus 4.6 <noreply@anthropic.com>"

3. git push -u origin feature/json-output
4. gh pr create --title "feat: 添加 JSON 输出格式支持" \
     --body "## Summary
     - 新增 --format json 参数
     - 新增 JsonFormatter 类
     - 全部测试通过"
```

从需求描述到 PR 创建，整个过程不到五分钟。

### 回顾：Agent 循环的具体体现

回看整个过程，它完美地映射到了本书前几章介绍的 Agent 核心概念：

```mermaid
flowchart LR
    A[用户需求] --> B[探索代码库]
    B --> C[制定计划]
    C --> D[编辑代码]
    D --> E[运行测试]
    E --> F{测试通过？}
    F -- 否 --> G[分析错误]
    G --> D
    F -- 是 --> H[提交与发布]

    style A fill:#e1f5fe
    style F fill:#fff9c4
    style H fill:#c8e6c9
```

这就是 ReAct 循环（第 3 章）+ 工具使用（第 4 章）+ 规划（第 7 章）在真实场景中的完整体现。Agent 不是一次性生成所有代码，而是通过**多轮交互**，在思考、执行、观察之间反复切换，逐步逼近目标。

---

## 10.7 小结

本章以 Claude Code 为案例，展示了代码 Agent 如何将前几章的理论概念落地为一个完整的产品。让我们提炼几个关键认知：

**工具设计决定 Agent 能力边界。** Claude Code 的七个核心工具（Read、Edit、Write、Bash、Grep、Glob、Agent）覆盖了软件开发的完整生命周期。每个工具的设计都遵循"做一件事，做到极致"的原则，而 Agent 的智能体现在如何组合这些简单工具完成复杂任务。

**安全不是事后补丁，而是架构的一部分。** 三层权限模型（自动允许、需要确认、始终阻止）从设计之初就嵌入了系统。Hooks 机制进一步允许用户在不修改 Agent 核心逻辑的情况下注入安全策略。

**子进程 Agent 是规模化的关键。** 当任务复杂度超出单个 Agent 的处理能力时，子进程 Agent 提供了"分而治之"的方案。隔离执行和并行处理两种模式，分别解决了安全性和效率问题。

**代码是 Agent 的最佳练兵场。** 明确的反馈信号、丰富的工具生态、天然可分解的任务结构——这三个特性使代码成为 Agent 技术最先成熟的应用领域。今天在代码 Agent 中验证的架构模式，明天将扩展到更多领域。

从自动补全到自主完成端到端开发，代码 Agent 正在重新定义"编程"这个行为本身。开发者的角色正从"写代码的人"转变为"指导 Agent 写代码的人"——这不是替代，而是一次深刻的能力放大。
