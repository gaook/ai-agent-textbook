"""
第 7 章 配套代码：自适应规划 Agent

演示一个带规划能力的 Agent，能够：
1. 接收复杂任务，调用 Claude API 生成结构化计划
2. 逐步执行每个子任务
3. 如果某步失败，根据上下文重新规划后续步骤

使用方法：
    export ANTHROPIC_API_KEY="your-key"
    python3 planning_agent.py

依赖：pip install anthropic
"""

import json
import anthropic

# ── LLM 调用封装 ──────────────────────────────────────────────

def call_llm(client: anthropic.Anthropic, system: str, prompt: str) -> str:
    """调用 Claude API 并返回文本响应。"""
    resp = client.messages.create(
        model="claude-sonnet-4-20250514",
        max_tokens=2048,
        system=system,
        messages=[{"role": "user", "content": prompt}],
    )
    return resp.content[0].text


# ── 规划：生成结构化计划 ──────────────────────────────────────

PLAN_SYSTEM = (
    "你是一个任务规划专家。给定一个任务描述，将其分解为 3-6 个具体的执行步骤。"
    "每个步骤应当可独立验证、单一职责。"
    '以 JSON 格式返回，格式为：{"steps": [{"id": 1, "title": "...", "detail": "..."}]}'
    "只返回 JSON，不要其他内容。"
)

def generate_plan(client: anthropic.Anthropic, task: str) -> dict:
    """调用 LLM 将任务分解为结构化步骤列表。"""
    raw = call_llm(client, PLAN_SYSTEM, f"任务：{task}")
    plan = json.loads(raw)
    # 初始化状态
    for step in plan["steps"]:
        step["status"] = "pending"
        step["result"] = None
    return plan


# ── 执行：逐步执行子任务 ─────────────────────────────────────

EXEC_SYSTEM = (
    "你是一个任务执行助手。给定一个具体的子任务和当前上下文，"
    "模拟执行该任务并返回执行结果。"
    '以 JSON 格式返回：{"success": true/false, "output": "执行结果描述"}'
    "如果任务无法完成，success 设为 false 并在 output 中说明原因。"
    "只返回 JSON，不要其他内容。"
)

def execute_step(client: anthropic.Anthropic, step: dict, context: list[str]) -> dict:
    """执行单个步骤，返回 {success, output}。"""
    ctx = "\n".join(context) if context else "（无前置上下文）"
    prompt = f"上下文:\n{ctx}\n\n请执行以下子任务:\n标题: {step['title']}\n详情: {step['detail']}"
    raw = call_llm(client, EXEC_SYSTEM, prompt)
    return json.loads(raw)


# ── 重新规划：失败时生成新的后续步骤 ─────────────────────────

REPLAN_SYSTEM = (
    "你是一个任务规划专家。一个多步骤计划在执行过程中某一步失败了。"
    "根据已完成的步骤、失败信息和原始目标，生成修订后的后续步骤。"
    '以 JSON 格式返回：{"steps": [{"id": 1, "title": "...", "detail": "..."}]}'
    "只返回 JSON，不要其他内容。"
)

def replan(
    client: anthropic.Anthropic,
    task: str,
    old_plan: dict,
    failed_step: dict,
    error: str,
    context: list[str],
) -> dict:
    """当某步失败时，结合上下文重新规划后续步骤。"""
    completed = [s for s in old_plan["steps"] if s["status"] == "completed"]
    prompt = (
        f"原始任务: {task}\n"
        f"已完成步骤: {json.dumps(completed, ensure_ascii=False)}\n"
        f"失败步骤: {failed_step['title']}\n"
        f"失败原因: {error}\n"
        f"上下文:\n" + "\n".join(context) + "\n"
        f"请生成修订后的后续步骤。"
    )
    raw = call_llm(client, REPLAN_SYSTEM, prompt)
    new_plan = json.loads(raw)
    for step in new_plan["steps"]:
        step["status"] = "pending"
        step["result"] = None
    return new_plan


# ── 主循环 ────────────────────────────────────────────────────

MAX_REPLANS = 2  # 最多重新规划次数，防止无限循环

def run_agent(task: str):
    """主函数：规划 → 执行 → 必要时重新规划。"""
    client = anthropic.Anthropic()
    replan_count = 0
    context: list[str] = []

    print(f"{'=' * 40}")
    print(f"=== Planning Agent ===")
    print(f"任务: {task}\n")

    # 第一步：生成初始计划
    print("--- 生成计划 ---")
    plan = generate_plan(client, task)
    total = len(plan["steps"])
    print(f"计划包含 {total} 个步骤:")
    for s in plan["steps"]:
        print(f"  [{s['id']}] {s['title']}")
    print()

    # 第二步：逐步执行
    while True:
        pending = [s for s in plan["steps"] if s["status"] == "pending"]
        if not pending:
            break

        step = pending[0]
        idx = plan["steps"].index(step) + 1
        total = len(plan["steps"])
        print(f"--- 执行步骤 {idx}/{total}: {step['title']} ---")
        step["status"] = "in_progress"

        result = execute_step(client, step, context)

        if result.get("success", False):
            step["status"] = "completed"
            step["result"] = result["output"]
            context.append(f"[已完成] {step['title']}: {result['output']}")
            print(f"  [已完成] {result['output']}\n")
        else:
            step["status"] = "failed"
            error_msg = result.get("output", "未知错误")
            context.append(f"[失败] {step['title']}: {error_msg}")
            print(f"  [失败] {error_msg}")

            if replan_count >= MAX_REPLANS:
                print(f"\n已达到最大重新规划次数 ({MAX_REPLANS})，终止执行。")
                break

            print(f"  → 触发重新规划...\n")
            replan_count += 1
            new_plan = replan(client, task, plan, step, error_msg, context)
            # 保留已完成的步骤，替换后续步骤
            completed_steps = [s for s in plan["steps"] if s["status"] == "completed"]
            plan["steps"] = completed_steps + new_plan["steps"]
            print(f"  新计划包含 {len(new_plan['steps'])} 个后续步骤:")
            for s in new_plan["steps"]:
                print(f"    [{s['id']}] {s['title']}")
            print()

    # 汇总
    print("=" * 40)
    print("执行完毕。结果汇总：")
    for s in plan["steps"]:
        icon = {"completed": "OK", "failed": "FAIL", "pending": "SKIP"}.get(s["status"], "?")
        print(f"  [{icon}] {s['title']}")


# ── 入口 ──────────────────────────────────────────────────────

if __name__ == "__main__":
    example_task = "创建一个 Python 命令行工具，能够统计指定目录下各类型文件的数量和总大小，支持按大小排序输出"
    run_agent(example_task)
