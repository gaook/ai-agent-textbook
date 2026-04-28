"""
第 9 章配套代码：简化版 Skill 框架

演示 Skill 的核心机制：注册、触发匹配、上下文注入、执行。
运行方式：python3 skill_framework.py
"""

from __future__ import annotations

from dataclasses import dataclass, field


# ============================================================
# 第一部分：Skill 基础定义
# ============================================================

@dataclass
class Skill:
    """Skill 基类：一个可复用的能力模块。

    Attributes:
        name: 技能名称，同时也是 slash 命令名（如 "commit"）
        description: 技能的简要说明
        trigger: 触发条件描述，用于隐式匹配（逗号或顿号分隔的关键词）
        tools: 该 Skill 可调用的工具名列表
        prompt_template: Skill 的核心指令模板
    """
    name: str
    description: str
    trigger: str
    tools: list[str] = field(default_factory=list)
    prompt_template: str = ""


# ============================================================
# 第二部分：Skill 注册中心
# ============================================================

class SkillRegistry:
    """Skill 注册中心：管理所有已注册的 Skill，并提供匹配能力。"""

    def __init__(self):
        self._skills: dict[str, Skill] = {}

    def register(self, skill: Skill) -> None:
        """注册一个 Skill。"""
        self._skills[skill.name] = skill
        print(f"  [注册] Skill '{skill.name}' 已注册")

    def list_skills(self) -> list[Skill]:
        """列出所有已注册的 Skill。"""
        return list(self._skills.values())

    def match(self, user_input: str) -> Skill | None:
        """根据用户输入匹配合适的 Skill。

        匹配策略：
        1. 显式触发：输入以 / 开头，精确匹配 Skill 名
        2. 隐式触发：遍历所有 Skill 的触发关键词，找到第一个匹配
        """
        stripped = user_input.strip()

        # 策略 1：显式 slash 命令匹配
        if stripped.startswith("/"):
            cmd = stripped.split()[0][1:]  # 取 slash 后的第一个词
            if cmd in self._skills:
                return self._skills[cmd]
            return None

        # 策略 2：隐式关键词匹配
        input_lower = stripped.lower()
        for skill in self._skills.values():
            # 触发条件中的关键词用顿号或逗号分隔
            keywords = [
                kw.strip()
                for kw in skill.trigger.replace(",", "、").split("、")
                if kw.strip()
            ]
            if any(kw in input_lower for kw in keywords):
                return skill

        return None


# ============================================================
# 第三部分：Skill 执行引擎
# ============================================================

class SkillExecutor:
    """Skill 执行引擎：模拟 Agent 执行 Skill 的过程。

    在真实系统中，这里会调用 LLM 并注入 prompt template；
    在本演示中，我们用打印来展示执行流程。
    """

    def __init__(self, registry: SkillRegistry):
        self.registry = registry

    def execute(self, user_input: str) -> None:
        """处理用户输入：匹配 Skill 并执行。"""
        print(f"\n{'='*60}")
        print(f"用户输入：{user_input}")
        print(f"{'='*60}")

        skill = self.registry.match(user_input)

        if skill is None:
            print("未匹配到任何 Skill，使用 Agent 通用能力处理。")
            return

        print(f"匹配到 Skill：{skill.name}")
        print(f"  描述：{skill.description}")
        print(f"  可用工具：{', '.join(skill.tools)}")
        print()

        # 模拟 prompt template 注入
        print("--- 注入 Prompt Template 到对话上下文 ---")
        print(skill.prompt_template)
        print("--- Prompt Template 注入完毕 ---")
        print()
        print(f"Agent 现在按照 '{skill.name}' Skill 的指令执行任务...")
        print("（在真实系统中，LLM 会读取上述模板并逐步执行）")


# ============================================================
# 第四部分：定义示例 Skill
# ============================================================

def create_sample_skills() -> list[Skill]:
    """创建几个示例 Skill，演示不同类型的能力模块。"""

    commit_skill = Skill(
        name="commit",
        description="分析代码变更并智能提交",
        trigger="提交、commit、提交代码",
        tools=["Bash", "Read"],
        prompt_template="""## Git 智能提交流程

1. 运行 `git status` 查看所有变更文件
2. 运行 `git diff` 查看具体变更内容
3. 运行 `git log --oneline -5` 查看最近提交风格
4. 分析变更内容，判断变更类型（新功能/修复/重构/文档）
5. 撰写 commit message（遵循项目已有的风格）
6. 运行 `git add`（注意：跳过 .env 等敏感文件）
7. 执行 `git commit`
8. 验证提交是否成功

注意事项：
- pre-commit hook 失败时，分析原因并修复，然后创建新提交
- 绝不使用 --no-verify 跳过 hook""",
    )

    code_review_skill = Skill(
        name="code-review",
        description="对代码进行深度审查",
        trigger="代码审查、review、检查代码、code review",
        tools=["Read", "Grep", "Glob", "Bash"],
        prompt_template="""## 代码审查流程

### 第一步：确认审查范围
- 用户指定了文件 → 审查指定文件
- 用户指定了 PR  → 通过 `gh pr diff` 获取变更
- 都没指定       → 审查 `git diff HEAD~1` 的变更

### 第二步：逐文件深度审查
对每个文件检查以下维度：
1. 正确性：逻辑错误、边界条件、空指针
2. 安全性：注入攻击、敏感信息泄露、权限校验
3. 性能：N+1 查询、不必要的循环、内存泄漏
4. 可读性：命名规范、函数长度、注释质量
5. 测试覆盖：关键逻辑是否有测试

### 第三步：输出审查报告
格式：
- 严重问题（必须修复）
- 建议改进（推荐修复）
- 代码亮点（好的设计也要肯定）""",
    )

    pdf_skill = Skill(
        name="pdf",
        description="处理 PDF 文件（读取、创建、合并、拆分）",
        trigger="pdf、PDF",
        tools=["Read", "Bash"],
        prompt_template="""## PDF 处理流程

根据用户需求选择操作：

### 读取 PDF
- 使用 Read 工具读取 PDF 文件内容
- 提取文本和表格数据

### 创建 PDF
- 使用 reportlab 或类似工具创建新 PDF
- 支持添加文本、图片、表格

### 合并 PDF
- 将多个 PDF 文件合并为一个
- 保持原有的页面顺序

### 拆分 PDF
- 按页码范围拆分 PDF
- 输出为多个独立文件""",
    )

    return [commit_skill, code_review_skill, pdf_skill]


# ============================================================
# 第五部分：端到端演示
# ============================================================

def main():
    print("=" * 60)
    print("  简化版 Skill 框架演示")
    print("  第 9 章：Agent Skills——可复用的能力模块")
    print("=" * 60)

    # 1. 创建注册中心并注册 Skill
    print("\n【第一步】注册 Skill...")
    registry = SkillRegistry()
    for skill in create_sample_skills():
        registry.register(skill)

    # 2. 列出所有已注册的 Skill
    print(f"\n已注册 {len(registry.list_skills())} 个 Skill：")
    for s in registry.list_skills():
        print(f"  /{s.name} — {s.description}")

    # 3. 模拟各种用户输入
    executor = SkillExecutor(registry)

    # 显式触发
    executor.execute("/commit")

    # 隐式触发
    executor.execute("帮我做一下代码审查")

    # 隐式触发（英文关键词）
    executor.execute("请把这份报告转成 PDF")

    # 无匹配
    executor.execute("今天天气怎么样？")

    print(f"\n{'='*60}")
    print("演示结束。")
    print("在真实的 Agent 系统中，匹配到 Skill 后，")
    print("其 prompt_template 会被注入到 LLM 的上下文中，")
    print("LLM 便按照模板中的策略逐步执行任务。")
    print(f"{'='*60}")


if __name__ == "__main__":
    main()
