"""
笔记管理 MCP Server
====================
演示 MCP 的三大原语：Resources、Tools、Prompts。
使用内存字典存储笔记，提供添加、搜索、读取和摘要功能。

运行方式:
    pip install mcp
    python note_server.py          # stdio 模式（供 MCP Client 调用）
    mcp dev note_server.py         # 启动 MCP Inspector 调试界面

配置方式（Claude Desktop 的 claude_desktop_config.json）:
    {
      "mcpServers": {
        "notes": {
          "command": "python3",
          "args": ["/absolute/path/to/note_server.py"]
        }
      }
    }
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
