# AI Agent 技术：原理与实践

> 面向开发者的 AI Agent 系统性教程，涵盖 2025-2026 年最新技术

## 目录

| 章 | 标题 | 文件 |
|---|------|------|
| 1 | [什么是 AI Agent](ch01-introduction.md) | `ch01-introduction.md` |
| 2 | [大模型基础能力](ch02-llm-foundations.md) | `ch02-llm-foundations.md` |
| 3 | [ReAct 与推理框架](ch03-react-reasoning.md) | `ch03-react-reasoning.md` |
| 4 | [工具使用（Tool Use）](ch04-tool-use.md) | `ch04-tool-use.md` |
| 5 | [MCP：模型上下文协议](ch05-mcp.md) | `ch05-mcp.md` |
| 6 | [记忆系统](ch06-memory.md) | `ch06-memory.md` |
| 7 | [规划与任务分解](ch07-planning.md) | `ch07-planning.md` |
| 8 | [多 Agent 系统](ch08-multi-agent.md) | `ch08-multi-agent.md` |
| 9 | [Agent Skills：可复用的能力模块](ch09-skills.md) | `ch09-skills.md` |
| 10 | [代码 Agent 实战](ch10-code-agent.md) | `ch10-code-agent.md` |
| 11 | [Computer Use Agent](ch11-computer-use.md) | `ch11-computer-use.md` |
| 12 | [评估与安全](ch12-evaluation-safety.md) | `ch12-evaluation-safety.md` |
| 13 | [前沿与展望](ch13-future.md) | `ch13-future.md` |

## 读者要求

- 熟悉 Python 编程
- 了解深度学习基本概念（Transformer、注意力机制）
- 有基本的 API 调用经验

## 环境准备

```bash
# Python 3.11+
pip install anthropic              # Anthropic Python SDK
npm install -g @anthropic-ai/claude-code  # Claude Code CLI

# 可选
pip install mcp                    # MCP Python SDK
pip install claude-agent-sdk       # Claude Agent SDK
```

## 配套代码

每章的实践代码位于 `code/` 目录下对应的子文件夹中。

## 约定

- **代码示例**：完整可运行，使用 Claude API / Claude Agent SDK
- **图示**：Mermaid 流程图 + 表格 + ASCII 示意图
- **术语**：首次出现时给出英文原文，后续使用中文
