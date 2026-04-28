#!/usr/bin/env python3
"""
将 AI Agent 教材的所有 Markdown 章节合并导出为一个精美的单页 HTML 书。
用法: python3 build_html.py
输出: ai-agent-textbook.html
"""

import re
import subprocess
import json
from pathlib import Path

BOOK_DIR = Path(__file__).parent
OUTPUT = BOOK_DIR / "ai-agent-textbook.html"

CHAPTERS = [
    "ch01-introduction.md",
    "ch02-llm-foundations.md",
    "ch03-react-reasoning.md",
    "ch04-tool-use.md",
    "ch05-mcp.md",
    "ch06-memory.md",
    "ch07-planning.md",
    "ch08-multi-agent.md",
    "ch09-skills.md",
    "ch10-code-agent.md",
    "ch11-computer-use.md",
    "ch12-evaluation-safety.md",
    "ch13-future.md",
]

# ── Mermaid 块预处理 ─────────────────────────────────────────────
MERMAID_RE = re.compile(r"```mermaid\s*\n(.*?)```", re.DOTALL)
_mermaid_store: list[str] = []

def _stash_mermaid(m: re.Match) -> str:
    """将 mermaid 块暂存，用占位符替代，避免 pandoc 转义"""
    idx = len(_mermaid_store)
    _mermaid_store.append(m.group(1).strip())
    return f"MERMAID_PLACEHOLDER_{idx}"

def _restore_mermaid(html: str) -> str:
    """将占位符替换为真正的 mermaid div"""
    def _repl(m: re.Match) -> str:
        idx = int(m.group(1))
        code = _mermaid_store[idx]
        return f'<div class="mermaid">\n{code}\n</div>'
    # 占位符可能被 pandoc 包进 <p> 标签
    html = re.sub(r"<p>MERMAID_PLACEHOLDER_(\d+)</p>", _repl, html)
    html = re.sub(r"MERMAID_PLACEHOLDER_(\d+)", _repl, html)
    return html

# ── 用 pandoc 把每章 MD 转为 HTML 片段 ──────────────────────────
def md_to_html(md_path: Path) -> str:
    """调用 pandoc 将单个 md 文件转为 HTML 片段，保留 mermaid 原始源码"""
    md_text = md_path.read_text(encoding="utf-8")
    # 先把 mermaid 块抽出来
    md_text = MERMAID_RE.sub(_stash_mermaid, md_text)
    result = subprocess.run(
        ["pandoc", "--from=gfm", "--to=html5", "--no-highlight"],
        input=md_text, capture_output=True, text=True
    )
    if result.returncode != 0:
        print(f"  ⚠ pandoc warning for {md_path.name}: {result.stderr[:200]}")
    # 恢复 mermaid 块
    return _restore_mermaid(result.stdout)


def extract_title(html: str) -> str:
    """从 HTML 中提取第一个 h1 标题"""
    m = re.search(r"<h1[^>]*>(.*?)</h1>", html, re.DOTALL)
    return re.sub(r"<[^>]+>", "", m.group(1)).strip() if m else ""


def build_toc(chapters_html: list[tuple[str, str, str]]) -> str:
    """生成侧边栏目录 HTML"""
    items = []
    for ch_id, title, _ in chapters_html:
        short = title.split("：", 1)
        label = short[0] if len(short[0]) < 20 else title[:18] + "…"
        items.append(f'<a href="#{ch_id}" class="toc-item">{title}</a>')
    return "\n".join(items)


def main():
    print("📖 开始构建 HTML 书...")

    chapters_data = []  # (id, title, html_body)
    for fname in CHAPTERS:
        md_path = BOOK_DIR / fname
        if not md_path.exists():
            print(f"  ✗ 缺少 {fname}，跳过")
            continue
        print(f"  ✓ 转换 {fname}")
        html = md_to_html(md_path)
        title = extract_title(html)
        ch_id = fname.replace(".md", "")
        chapters_data.append((ch_id, title, html))

    toc_html = build_toc(chapters_data)

    # 章节内容
    body_parts = []
    for ch_id, title, html in chapters_data:
        body_parts.append(f'<section id="{ch_id}" class="chapter">\n{html}\n</section>')
    body_html = "\n\n".join(body_parts)

    full_html = HTML_TEMPLATE.replace("{{TOC}}", toc_html).replace("{{BODY}}", body_html)

    OUTPUT.write_text(full_html, encoding="utf-8")
    size_mb = OUTPUT.stat().st_size / 1024 / 1024
    print(f"\n✅ 导出完成: {OUTPUT}")
    print(f"   大小: {size_mb:.1f} MB")
    print(f"   章节: {len(chapters_data)} 章")


# ── HTML 模板 ───────────────────────────────────────────────────
HTML_TEMPLATE = r"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>AI Agent 技术：原理与实践</title>

<!-- Mermaid for diagrams -->
<script src="https://cdn.jsdelivr.net/npm/mermaid@11/dist/mermaid.min.js"></script>

<!-- highlight.js for code -->
<link rel="stylesheet" href="https://cdn.jsdelivr.net/gh/highlightjs/cdn-release@11/build/styles/github.min.css">
<script src="https://cdn.jsdelivr.net/gh/highlightjs/cdn-release@11/build/highlight.min.js"></script>

<style>
/* ── Reset & Base ─────────────────────────────────── */
*, *::before, *::after { box-sizing: border-box; margin: 0; padding: 0; }

:root {
  --sidebar-w: 280px;
  --bg: #fafafa;
  --bg-sidebar: #1e293b;
  --bg-sidebar-hover: #334155;
  --text: #1e293b;
  --text-light: #64748b;
  --text-sidebar: #cbd5e1;
  --accent: #3b82f6;
  --accent-light: #dbeafe;
  --border: #e2e8f0;
  --code-bg: #f1f5f9;
  --blockquote-bg: #f0f9ff;
  --blockquote-border: #3b82f6;
}

html { scroll-behavior: smooth; font-size: 16px; }

body {
  font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", "Noto Sans SC",
               "PingFang SC", "Microsoft YaHei", sans-serif;
  line-height: 1.75;
  color: var(--text);
  background: var(--bg);
}

/* ── Sidebar ──────────────────────────────────────── */
#sidebar {
  position: fixed;
  top: 0; left: 0;
  width: var(--sidebar-w);
  height: 100vh;
  background: var(--bg-sidebar);
  overflow-y: auto;
  padding: 1.5rem 0;
  z-index: 100;
  transition: transform 0.3s;
}

#sidebar .book-title {
  color: #f8fafc;
  font-size: 1.1rem;
  font-weight: 700;
  padding: 0 1.25rem 1rem;
  border-bottom: 1px solid #334155;
  margin-bottom: 0.75rem;
}

.toc-item {
  display: block;
  padding: 0.45rem 1.25rem;
  color: var(--text-sidebar);
  text-decoration: none;
  font-size: 0.85rem;
  border-left: 3px solid transparent;
  transition: all 0.15s;
}
.toc-item:hover, .toc-item.active {
  background: var(--bg-sidebar-hover);
  color: #f8fafc;
  border-left-color: var(--accent);
}

/* ── Mobile toggle ────────────────────────────────── */
#menu-toggle {
  display: none;
  position: fixed;
  top: 0.75rem; left: 0.75rem;
  z-index: 200;
  background: var(--bg-sidebar);
  color: #fff;
  border: none;
  border-radius: 6px;
  padding: 0.5rem 0.75rem;
  font-size: 1.2rem;
  cursor: pointer;
}

/* ── Main content ─────────────────────────────────── */
#content {
  margin-left: var(--sidebar-w);
  max-width: 52rem;
  padding: 3rem 3rem 6rem;
}

/* ── Typography ───────────────────────────────────── */
.chapter { margin-bottom: 5rem; }
.chapter + .chapter { border-top: 2px solid var(--border); padding-top: 3rem; }

h1 {
  font-size: 2rem;
  font-weight: 800;
  margin-bottom: 1.5rem;
  padding-bottom: 0.75rem;
  border-bottom: 3px solid var(--accent);
  color: var(--text);
}
h2 {
  font-size: 1.5rem;
  font-weight: 700;
  margin: 2.5rem 0 1rem;
  color: var(--text);
}
h3 {
  font-size: 1.2rem;
  font-weight: 600;
  margin: 2rem 0 0.75rem;
  color: var(--text);
}
h4 {
  font-size: 1.05rem;
  font-weight: 600;
  margin: 1.5rem 0 0.5rem;
}

p { margin-bottom: 1rem; }

a { color: var(--accent); text-decoration: none; }
a:hover { text-decoration: underline; }

strong { font-weight: 600; }

/* ── Lists ────────────────────────────────────────── */
ul, ol { margin: 0.5rem 0 1rem 1.5rem; }
li { margin-bottom: 0.35rem; }
li > ul, li > ol { margin-top: 0.25rem; margin-bottom: 0.25rem; }

/* ── Code ─────────────────────────────────────────── */
code {
  font-family: "JetBrains Mono", "Fira Code", "SF Mono", Menlo, monospace;
  font-size: 0.88em;
  background: var(--code-bg);
  padding: 0.15em 0.4em;
  border-radius: 4px;
}

pre {
  background: #0f172a;
  color: #e2e8f0;
  border-radius: 8px;
  padding: 1.25rem 1.5rem;
  overflow-x: auto;
  margin: 1rem 0 1.5rem;
  line-height: 1.55;
}
pre code {
  background: none;
  padding: 0;
  font-size: 0.85rem;
  color: inherit;
}

/* ── Tables ───────────────────────────────────────── */
table {
  width: 100%;
  border-collapse: collapse;
  margin: 1rem 0 1.5rem;
  font-size: 0.92rem;
}
th {
  background: var(--accent);
  color: #fff;
  font-weight: 600;
  padding: 0.6rem 0.85rem;
  text-align: left;
}
td {
  padding: 0.55rem 0.85rem;
  border-bottom: 1px solid var(--border);
}
tr:nth-child(even) td { background: #f8fafc; }
tr:hover td { background: var(--accent-light); }

/* ── Blockquote ───────────────────────────────────── */
blockquote {
  background: var(--blockquote-bg);
  border-left: 4px solid var(--blockquote-border);
  padding: 1rem 1.25rem;
  margin: 1rem 0 1.5rem;
  border-radius: 0 8px 8px 0;
  color: var(--text);
}
blockquote p:last-child { margin-bottom: 0; }

/* ── Mermaid ──────────────────────────────────────── */
.mermaid {
  text-align: center;
  margin: 1.5rem 0;
  padding: 1rem;
  background: #fff;
  border-radius: 8px;
  border: 1px solid var(--border);
}

/* ── Horizontal Rule ──────────────────────────────── */
hr {
  border: none;
  border-top: 1px solid var(--border);
  margin: 2rem 0;
}

/* ── Back to top ──────────────────────────────────── */
#back-top {
  position: fixed;
  bottom: 2rem; right: 2rem;
  background: var(--accent);
  color: #fff;
  border: none;
  border-radius: 50%;
  width: 44px; height: 44px;
  font-size: 1.3rem;
  cursor: pointer;
  opacity: 0;
  transition: opacity 0.3s;
  z-index: 100;
}
#back-top.show { opacity: 1; }

/* ── Print ────────────────────────────────────────── */
@media print {
  #sidebar, #menu-toggle, #back-top { display: none !important; }
  #content { margin-left: 0; max-width: 100%; padding: 0; }
  .chapter { page-break-before: always; }
  pre { white-space: pre-wrap; word-break: break-word; }
}

/* ── Responsive ───────────────────────────────────── */
@media (max-width: 900px) {
  #sidebar { transform: translateX(-100%); }
  #sidebar.open { transform: translateX(0); }
  #menu-toggle { display: block; }
  #content { margin-left: 0; padding: 3.5rem 1.25rem 4rem; }
}
</style>
</head>

<body>

<button id="menu-toggle" onclick="document.getElementById('sidebar').classList.toggle('open')">☰</button>

<nav id="sidebar">
  <div class="book-title">AI Agent 技术<br>原理与实践</div>
  {{TOC}}
</nav>

<main id="content">
{{BODY}}
</main>

<button id="back-top" onclick="window.scrollTo({top:0})">↑</button>

<script>
// ── Mermaid init ─────────────────────────────────
// mermaid 块已在 Python 构建阶段直接输出为 <div class="mermaid">
mermaid.initialize({
  startOnLoad: true,
  theme: 'default',
  flowchart: { useMaxWidth: true, htmlLabels: true },
  securityLevel: 'loose'
});

// ── highlight.js ─────────────────────────────────
document.querySelectorAll('pre code:not(.mermaid)').forEach(el => {
  hljs.highlightElement(el);
});

// ── Active TOC highlight ─────────────────────────
const tocLinks = document.querySelectorAll('.toc-item');
const chapters = document.querySelectorAll('.chapter');

const observer = new IntersectionObserver(entries => {
  entries.forEach(entry => {
    if (entry.isIntersecting) {
      tocLinks.forEach(l => l.classList.remove('active'));
      const link = document.querySelector(`.toc-item[href="#${entry.target.id}"]`);
      if (link) link.classList.add('active');
    }
  });
}, { rootMargin: '-10% 0px -80% 0px' });

chapters.forEach(ch => observer.observe(ch));

// ── Back to top visibility ───────────────────────
window.addEventListener('scroll', () => {
  document.getElementById('back-top').classList.toggle('show', window.scrollY > 600);
});

// ── Close sidebar on mobile after click ──────────
tocLinks.forEach(link => {
  link.addEventListener('click', () => {
    if (window.innerWidth <= 900) {
      document.getElementById('sidebar').classList.remove('open');
    }
  });
});
</script>

</body>
</html>
"""


if __name__ == "__main__":
    main()
