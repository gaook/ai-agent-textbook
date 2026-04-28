"""
第 8 章配套代码：技术博客写作团队（多 Agent 系统）

使用 Claude Agent SDK 构建一个 Orchestrator-Worker 模式的多 Agent 系统。
包含三个专业 Worker Agent（研究员、作者、编辑）和一个 Orchestrator。

运行方式：
    pip install claude-agent-sdk
    python blog_team.py

可选参数：
    python blog_team.py "你想要的博客主题"
"""

import sys
import anyio
from claude_agent_sdk import (
    query,
    tool,
    create_sdk_mcp_server,
    ClaudeAgentOptions,
    AssistantMessage,
    TextBlock,
    HookMatcher,
)

# ── 配置 ──────────────────────────────────────────────────

DEFAULT_TOPIC = "Python 中的异步编程：从 asyncio 到实战"

# 各 Agent 的最大推理轮数
RESEARCHER_MAX_TURNS = 3
WRITER_MAX_TURNS = 3
EDITOR_MAX_TURNS = 2
ORCHESTRATOR_MAX_TURNS = 10


# ── 辅助函数 ──────────────────────────────────────────────

async def run_sub_agent(
    prompt: str,
    system_prompt: str,
    max_turns: int = 3,
) -> str:
    """启动一个子 Agent，收集其全部文本输出并返回。"""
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


# ── Worker Agent 工具定义 ─────────────────────────────────

@tool(
    "research",
    "调研指定技术主题，返回结构化的技术素材（关键概念、核心原理、代码示例、参考来源）",
    {"topic": str},
)
async def research_tool(args):
    """研究员 Agent：收集和整理技术资料。"""
    result = await run_sub_agent(
        prompt=(
            f"请深入调研以下技术主题，整理出关键概念、核心原理、"
            f"典型应用场景和代码示例：\n\n{args['topic']}"
        ),
        system_prompt=(
            "你是一位资深技术研究员。你的任务是收集和整理技术资料。\n"
            "输出格式要求：\n"
            "## 核心概念\n（列出 3-5 个关键概念及定义）\n"
            "## 技术原理\n（深入解释底层机制）\n"
            "## 应用场景\n（2-3 个典型应用场景）\n"
            "## 代码示例\n（提供可运行的代码片段）\n"
            "确保信息准确、有深度，适合写技术博客使用。"
        ),
        max_turns=RESEARCHER_MAX_TURNS,
    )
    return {"content": [{"type": "text", "text": result}]}


@tool(
    "write_article",
    "根据调研素材撰写技术博客文章",
    {"materials": str, "topic": str},
)
async def write_tool(args):
    """作者 Agent：将素材写成高质量博客文章。"""
    result = await run_sub_agent(
        prompt=(
            f"请根据以下素材，撰写一篇关于「{args['topic']}」的技术博客文章。\n\n"
            f"素材：\n{args['materials']}"
        ),
        system_prompt=(
            "你是一位技术博客作者，擅长将复杂技术概念写成通俗易懂的文章。\n"
            "文章要求：\n"
            "1. 标题吸引人\n"
            "2. 开头用一个实际问题引入\n"
            "3. 中间深入浅出讲解核心概念\n"
            "4. 包含完整的代码示例，带注释\n"
            "5. 结尾总结要点并给出下一步学习建议\n"
            "使用 Markdown 格式，语言风格亲切专业，字数 1500-2500 字。"
        ),
        max_turns=WRITER_MAX_TURNS,
    )
    return {"content": [{"type": "text", "text": result}]}


@tool(
    "edit_article",
    "审校技术文章，检查准确性、可读性和结构，返回修改建议或定稿",
    {"article": str},
)
async def edit_tool(args):
    """编辑 Agent：审校文章并给出修改建议或批准定稿。"""
    result = await run_sub_agent(
        prompt=(
            f"请审校以下技术博客文章，检查技术准确性、逻辑连贯性、"
            f"语言表达和结构完整性：\n\n{args['article']}"
        ),
        system_prompt=(
            "你是一位资深技术编辑。你的任务是审校文章并提出具体修改建议。\n"
            "审校要点：\n"
            "1. 技术事实是否准确\n"
            "2. 逻辑是否连贯\n"
            "3. 代码示例是否正确且可运行\n"
            "4. 表达是否清晰，有无冗余\n"
            "5. 结构是否完整（引言、正文、总结）\n\n"
            "输出格式：\n"
            "- 如果文章质量良好，输出修订后的定稿版本，末尾标注 [APPROVED]\n"
            "- 如果需要大幅修改，列出具体修改建议，末尾标注 [NEEDS_REVISION]"
        ),
        max_turns=EDITOR_MAX_TURNS,
    )
    return {"content": [{"type": "text", "text": result}]}


# ── 调试用 Hook ───────────────────────────────────────────

async def log_tool_calls(input_data, tool_use_id, context):
    """在每次工具调用前打印日志，便于观察执行流程。"""
    tool_name = input_data.get("tool_name", "unknown")
    # 只记录我们自定义的工具调用
    if "blog-team" in tool_name:
        short_name = tool_name.split("__")[-1]
        print(f"\n{'='*60}")
        print(f"[Orchestrator] 正在调用: {short_name}")
        print(f"{'='*60}\n")
    return {}


# ── 主函数：组装并运行 Orchestrator ──────────────────────

async def main():
    topic = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_TOPIC

    # 将三个 Worker 工具注册到一个进程内 MCP Server
    worker_server = create_sdk_mcp_server(
        name="blog-team",
        version="1.0.0",
        tools=[research_tool, write_tool, edit_tool],
    )

    # Orchestrator 配置
    orchestrator_options = ClaudeAgentOptions(
        system_prompt=(
            "你是一个技术博客写作团队的协调者。你管理三位专业成员：\n\n"
            "1. **research** — 技术研究员，负责调研主题并收集素材\n"
            "2. **write_article** — 技术作者，负责将素材写成博客文章\n"
            "3. **edit_article** — 技术编辑，负责审校文章质量\n\n"
            "工作流程：\n"
            "1. 先调用 research 收集主题相关的技术素材\n"
            "2. 将素材传给 write_article 撰写文章初稿\n"
            "3. 将初稿传给 edit_article 审校\n"
            "4. 如果编辑返回 [NEEDS_REVISION]，将修改建议和原文一起交给"
            "   write_article 修改，然后再次审校（最多迭代 2 轮）\n"
            "5. 收到 [APPROVED] 后，将定稿文章完整输出给用户\n\n"
            "注意：你只负责协调，不要自己撰写内容。"
        ),
        max_turns=ORCHESTRATOR_MAX_TURNS,
        mcp_servers={"blog-team": worker_server},
        allowed_tools=[
            "mcp__blog-team__research",
            "mcp__blog-team__write_article",
            "mcp__blog-team__edit_article",
        ],
        hooks={
            "PreToolUse": [
                HookMatcher(matcher="*", hooks=[log_tool_calls]),
            ],
        },
    )

    # 启动
    print(f"{'='*60}")
    print(f"  技术博客写作团队")
    print(f"  主题：{topic}")
    print(f"{'='*60}\n")

    async for msg in query(
        prompt=f"请为以下主题创作一篇高质量的技术博客文章：{topic}",
        options=orchestrator_options,
    ):
        if isinstance(msg, AssistantMessage):
            for block in msg.content:
                if isinstance(block, TextBlock):
                    print(block.text, end="", flush=True)

    print(f"\n\n{'='*60}")
    print(f"  完成")
    print(f"{'='*60}")


if __name__ == "__main__":
    anyio.run(main)
