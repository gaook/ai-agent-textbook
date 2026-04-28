"""
第 6 章 配套代码：简易文件记忆系统

受 Claude Code 的 CLAUDE.md + Memory 机制启发，用 Python 实现一个基于文件的
Agent 记忆系统。

功能：
  - 记忆的增删查改（CRUD）
  - YAML frontmatter 元数据（类型、标题、创建时间、标签）
  - MEMORY.md 索引文件，启动时加载摘要
  - 基于关键词的检索 + 按类型过滤

用法：
    from file_memory import MemoryStore

    store = MemoryStore("./agent_memories")
    store.add("commit message 请用中文", mem_type="user", tags=["git", "偏好"])
    store.add("部署使用 GitHub Actions", mem_type="project", tags=["部署"])

    results = store.search("中文")
    results = store.search("部署", mem_type="project")

    store.list_all()
    store.delete(memory_id)
"""

import os
import re
import uuid
import datetime
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional


# ---------------------------------------------------------------------------
# 数据结构
# ---------------------------------------------------------------------------

@dataclass
class Memory:
    """一条记忆"""
    id: str
    content: str
    mem_type: str = "general"          # user / project / feedback / reference / general
    title: str = ""
    tags: list[str] = field(default_factory=list)
    created: str = ""

    def __post_init__(self):
        if not self.id:
            self.id = uuid.uuid4().hex[:8]
        if not self.created:
            self.created = datetime.date.today().isoformat()
        if not self.title:
            # 用内容的前 30 个字符作为默认标题
            self.title = self.content[:30].replace("\n", " ")

    # ---- 序列化 / 反序列化 --------------------------------------------------

    def to_markdown(self) -> str:
        """序列化为带 frontmatter 的 Markdown 文件内容"""
        lines = [
            "---",
            f"id: {self.id}",
            f"type: {self.mem_type}",
            f"title: {self.title}",
            f"created: {self.created}",
            f"tags: [{', '.join(self.tags)}]",
            "---",
            "",
            self.content,
            "",
        ]
        return "\n".join(lines)

    @classmethod
    def from_markdown(cls, text: str) -> "Memory":
        """从 Markdown 文件内容反序列化"""
        # 解析 frontmatter
        fm_match = re.match(r"^---\n(.*?)\n---\n", text, re.DOTALL)
        if not fm_match:
            raise ValueError("无法解析 frontmatter")

        fm_text = fm_match.group(1)
        content = text[fm_match.end():].strip()

        # 简易 YAML 解析（不依赖 PyYAML）
        meta: dict[str, str] = {}
        for line in fm_text.strip().splitlines():
            if ":" in line:
                key, val = line.split(":", 1)
                meta[key.strip()] = val.strip()

        # 解析 tags 列表
        tags_str = meta.get("tags", "[]")
        tags_str = tags_str.strip("[]")
        tags = [t.strip() for t in tags_str.split(",") if t.strip()]

        return cls(
            id=meta.get("id", ""),
            content=content,
            mem_type=meta.get("type", "general"),
            title=meta.get("title", ""),
            tags=tags,
            created=meta.get("created", ""),
        )

    def summary_line(self) -> str:
        """生成索引中的一行摘要"""
        tags_str = ", ".join(self.tags) if self.tags else ""
        return f"- **[{self.id}]** `{self.mem_type}` {self.title}  ({tags_str})"


# ---------------------------------------------------------------------------
# 记忆存储
# ---------------------------------------------------------------------------

class MemoryStore:
    """
    基于文件的记忆存储系统。

    目录结构：
        base_dir/
        ├── MEMORY.md          # 索引文件（所有记忆的摘要）
        ├── abc12345.md        # 单条记忆文件（以 id 命名）
        ├── def67890.md
        └── ...
    """

    def __init__(self, base_dir: str):
        self.base_dir = Path(base_dir)
        self.base_dir.mkdir(parents=True, exist_ok=True)
        self.memories: dict[str, Memory] = {}
        self._load_all()

    # ---- 公开 API -----------------------------------------------------------

    def add(
        self,
        content: str,
        mem_type: str = "general",
        title: str = "",
        tags: Optional[list[str]] = None,
    ) -> Memory:
        """添加一条新记忆，返回创建的 Memory 对象"""
        mem = Memory(
            id="",
            content=content,
            mem_type=mem_type,
            title=title,
            tags=tags or [],
        )
        self.memories[mem.id] = mem
        self._save_memory(mem)
        self._rebuild_index()
        print(f"[记忆系统] 已保存记忆 {mem.id}: {mem.title}")
        return mem

    def get(self, memory_id: str) -> Optional[Memory]:
        """根据 ID 获取一条记忆"""
        return self.memories.get(memory_id)

    def delete(self, memory_id: str) -> bool:
        """删除一条记忆"""
        if memory_id not in self.memories:
            print(f"[记忆系统] 未找到记忆 {memory_id}")
            return False
        del self.memories[memory_id]
        filepath = self.base_dir / f"{memory_id}.md"
        if filepath.exists():
            filepath.unlink()
        self._rebuild_index()
        print(f"[记忆系统] 已删除记忆 {memory_id}")
        return True

    def search(
        self,
        query: str,
        mem_type: Optional[str] = None,
        limit: int = 5,
    ) -> list[Memory]:
        """
        基于关键词搜索记忆。

        在标题、内容、标签中查找包含 query 的记忆。
        可选按 mem_type 过滤。
        """
        query_lower = query.lower()
        results: list[Memory] = []

        for mem in self.memories.values():
            # 类型过滤
            if mem_type and mem.mem_type != mem_type:
                continue

            # 关键词匹配：在标题、内容、标签中搜索
            searchable = " ".join([
                mem.title,
                mem.content,
                " ".join(mem.tags),
            ]).lower()

            if query_lower in searchable:
                results.append(mem)

        # 简单排序：优先匹配标题和标签的
        def relevance(m: Memory) -> int:
            score = 0
            if query_lower in m.title.lower():
                score += 2
            if any(query_lower in tag.lower() for tag in m.tags):
                score += 1
            return -score  # 负数用于降序

        results.sort(key=relevance)
        return results[:limit]

    def list_all(self, mem_type: Optional[str] = None) -> list[Memory]:
        """列出所有记忆（可按类型过滤）"""
        memories = list(self.memories.values())
        if mem_type:
            memories = [m for m in memories if m.mem_type == mem_type]
        return sorted(memories, key=lambda m: m.created, reverse=True)

    def get_index_content(self) -> str:
        """返回索引文件的内容（可注入 LLM 上下文）"""
        index_path = self.base_dir / "MEMORY.md"
        if index_path.exists():
            return index_path.read_text(encoding="utf-8")
        return ""

    # ---- 内部方法 -----------------------------------------------------------

    def _load_all(self):
        """从磁盘加载所有记忆文件"""
        for filepath in self.base_dir.glob("*.md"):
            if filepath.name == "MEMORY.md":
                continue
            try:
                text = filepath.read_text(encoding="utf-8")
                mem = Memory.from_markdown(text)
                self.memories[mem.id] = mem
            except (ValueError, KeyError) as e:
                print(f"[记忆系统] 跳过无法解析的文件 {filepath.name}: {e}")

    def _save_memory(self, mem: Memory):
        """将一条记忆写入磁盘"""
        filepath = self.base_dir / f"{mem.id}.md"
        filepath.write_text(mem.to_markdown(), encoding="utf-8")

    def _rebuild_index(self):
        """重建 MEMORY.md 索引文件"""
        lines = [
            "# Agent 记忆索引",
            "",
            f"共 {len(self.memories)} 条记忆 | "
            f"更新时间: {datetime.datetime.now().strftime('%Y-%m-%d %H:%M')}",
            "",
        ]

        # 按类型分组
        by_type: dict[str, list[Memory]] = {}
        for mem in self.memories.values():
            by_type.setdefault(mem.mem_type, []).append(mem)

        for mtype, mems in sorted(by_type.items()):
            lines.append(f"## {mtype}")
            lines.append("")
            for mem in sorted(mems, key=lambda m: m.created, reverse=True):
                lines.append(mem.summary_line())
            lines.append("")

        index_path = self.base_dir / "MEMORY.md"
        index_path.write_text("\n".join(lines), encoding="utf-8")


# ---------------------------------------------------------------------------
# 演示
# ---------------------------------------------------------------------------

def demo():
    """演示记忆系统的基本用法"""
    import tempfile

    print("=" * 60)
    print("文件记忆系统演示")
    print("=" * 60)

    # 使用临时目录
    with tempfile.TemporaryDirectory() as tmpdir:
        store = MemoryStore(tmpdir)

        # 添加记忆
        print("\n--- 添加记忆 ---")
        store.add(
            "commit message 请用中文，PR 描述也用中文。",
            mem_type="user",
            title="提交信息语言偏好",
            tags=["git", "偏好", "中文"],
        )
        store.add(
            "本项目使用 GitHub Actions 自动部署。\n"
            "- main 分支推送后自动部署到 staging\n"
            "- 打 tag 后自动部署到 production",
            mem_type="project",
            title="部署流程",
            tags=["部署", "CI/CD"],
        )
        store.add(
            "不要使用 TypeScript 的 any 类型，用 unknown 代替。",
            mem_type="feedback",
            title="TypeScript 类型规范",
            tags=["TypeScript", "代码规范"],
        )
        store.add(
            "API 文档在 docs/api/ 目录，使用 OpenAPI 3.0 格式。",
            mem_type="reference",
            title="API 文档位置",
            tags=["文档", "API"],
        )

        # 查看索引
        print("\n--- 记忆索引 ---")
        print(store.get_index_content())

        # 搜索
        print("--- 搜索：'中文' ---")
        results = store.search("中文")
        for mem in results:
            print(f"  [{mem.id}] {mem.title}: {mem.content[:50]}...")

        print("\n--- 搜索：'部署'（仅 project 类型）---")
        results = store.search("部署", mem_type="project")
        for mem in results:
            print(f"  [{mem.id}] {mem.title}: {mem.content[:50]}...")

        # 列出所有
        print("\n--- 所有记忆 ---")
        for mem in store.list_all():
            print(f"  [{mem.mem_type:10s}] {mem.title}")

        # 删除
        print("\n--- 删除第一条记忆 ---")
        first_id = list(store.memories.keys())[0]
        store.delete(first_id)
        print(f"  剩余 {len(store.memories)} 条记忆")

    print("\n演示完成。")


if __name__ == "__main__":
    demo()
