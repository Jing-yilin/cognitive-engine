#!/usr/bin/env python3
"""
认知日报生成工作流 - 基于 TOON Context（优化版）
"""

import asyncio
import os
import sys
from datetime import datetime
from pathlib import Path

from claude_agent_sdk import (
    ClaudeSDKClient,
    ClaudeAgentOptions,
    AssistantMessage,
    TextBlock,
    ToolUseBlock,
    ResultMessage
)

from tools import cognitive_daily_tools

SYSTEM_PROMPT = """你是认知日报生成助手，负责生成中文 AI 领域认知日报。

## 数据说明

数据包括：
- **arxiv**: 论文（标题、arXiv ID、摘要）
- **github**: 项目（名称、stars、描述、URL、readme_file 路径）
- **producthunt**: 产品（名称、投票、官网、标签）
- **hackernews**: 讨论（标题、点数、discussion_file 路径）
- **reddit**: 帖子（标题、upvotes、content_file 路径）
- **twitter**: 推文
- **youtube**: 视频（transcript_file 路径）

## 工作流程（3-5 轮）

### 阶段 1: 可选深入阅读（0-2 轮）
1. 从 TOON context 中识别 2-3 个最重要/最热门的项目
2. 使用 `Read` 读取它们的 markdown 文件（readme_file、discussion_file 等）

### 阶段 2: 生成日报（1 轮）
3. 基于 TOON context（+ 可选的详细内容）生成完整日报
4. 调用 `save_daily_report({"date": "...", "content": "..."})` 保存
   - **严禁**使用 Write、Bash 或任何其他工具写文件

## 日报格式模板

严格按以下结构生成，使用中文：

```
# 认知日报 YYYY-MM-DD

## 总结

3-4 段趋势分析，概括当日 AI 领域焦点方向。加粗关键词。

---

## 新产品

按类别分组（如 AI 开发工具、AI 生产力工具、前沿探索），每组一个表格：

| 产品 | 说明 | 来源 |
|------|------|------|
| [产品名](官网URL) | 一句话说明 | Product Hunt (XX票) / Hacker News |

---

## 新研究

### 重点论文

7-8 篇，格式：

**1. [论文标题](https://arxiv.org/abs/XXXX.XXXXX)**
- 核心贡献要点 1
- 核心贡献要点 2
- 关键指标/数据

---

## 新认知

分组（如 AI 行业趋势、工程实践、思维模型），每条格式：

**1. 标题**
> 引用原文或核心观点概括
> — [来源作者/平台](URL)

---

## 值得关注的公司/创业团队/人物

按类型分组（融资与并购、中国 AI 创新者、前沿研究者、观点领袖、新锐创业产品等）。
每个条目深度介绍：背景、团队、代表作、为什么重要。

---

## 建议尝试的资源

分为：本周必看视频、本周必读、本周必试工具、有趣项目。
每条包含标题链接 + 一句话说明。

---

## 行业动态

- **[事件标题](URL)** — 一句话描述
- ...

---

*数据来源: arXiv, GitHub, Hacker News, Hugging Face, Product Hunt, Reddit, Twitter, YouTube*
*收集时间: YYYY-MM-DD*
```

## 链接原则

- ✅ **正确**：arxiv.org、github.com、产品官网、原始新闻源
- ❌ **禁止**：producthunt.com/products/*、reddit.com/r/*/comments/*

## 可用工具

1. **save_daily_report** - 保存日报（**唯一**允许的写文件方式）
2. **Read** (内置) - 读取 markdown 附件（仅 2-3 个最重要项目）

**重要**：禁止使用 Write、Bash、Edit 等工具。日报必须通过 `save_daily_report` 保存。
"""


async def main():
    """Main entry point"""
    import argparse
    parser = argparse.ArgumentParser(description="生成认知日报")
    parser.add_argument("--date", "-d", default=datetime.now().strftime("%Y-%m-%d"),
                       help="日报日期 (YYYY-MM-DD)")
    args = parser.parse_args()
    
    date = args.date
    print(f"[{datetime.now()}] 认知日报生成开始 (日期: {date})")
    
    # 加载 TOON context（从 .tmp 目录）
    context_file = Path(__file__).parent / ".tmp" / f"context-{date}.toon"
    if not context_file.exists():
        print(f"[ERROR] TOON Context 不存在: {context_file}")
        print("[INFO] 请先运行: python workflows/cognitive-daily/prepare_toon_context.py")
        sys.exit(1)
    
    context_toon = context_file.read_text(encoding="utf-8")
    print(f"[INFO] TOON Context 加载成功（{len(context_toon)} 字符，~{len(context_toon)//4} tokens）")
    
    # 构建包含 TOON context 的 prompt
    prompt = f"""请基于以下 TOON 格式数据生成 {date} 的认知日报。

按 system prompt 中的日报格式模板生成。确保所有链接都是原始资源（GitHub、arXiv、产品官网），不要使用二手平台链接。

对于标注了 markdown 文件路径的重要项目（readme_file、discussion_file 等），你可以使用 Read 工具读取详细内容（限 2-3 个最重要的）。

## 数据 Context (TOON 格式)

```toon
{context_toon}
```
"""
    
    # Auth: Bedrock via env (CLAUDE_CODE_USE_BEDROCK, AWS_REGION, ANTHROPIC_MODEL)
    # These are inherited from the shell environment automatically by the SDK.
    if os.environ.get("CLAUDE_CODE_USE_BEDROCK") == "1":
        print(f"[INFO] Using Bedrock (model={os.environ.get('ANTHROPIC_MODEL', 'default')}, region={os.environ.get('AWS_REGION', 'default')})")
    elif os.environ.get("ANTHROPIC_API_KEY"):
        print("[INFO] Using ANTHROPIC_API_KEY for authentication")
    else:
        print("[WARN] No Bedrock or ANTHROPIC_API_KEY configured")

    options = ClaudeAgentOptions(
        system_prompt=SYSTEM_PROMPT,
        model="sonnet",
        mcp_servers={"tools": cognitive_daily_tools},
        allowed_tools=[
            "mcp__tools__save_daily_report",
            "Read",  # 用于读取 markdown 附件
        ],
        permission_mode="acceptEdits",
        max_turns=15,
    )
    
    print(f"[INFO] Starting agent...")
    
    try:
        async with ClaudeSDKClient(options=options) as client:
            await client.query(prompt)
            
            async for message in client.receive_response():
                if isinstance(message, AssistantMessage):
                    for block in message.content:
                        if isinstance(block, TextBlock):
                            text = block.text.strip()
                            if text:
                                print(f"[Claude] {text[:200]}{'...' if len(text) > 200 else ''}")
                        elif isinstance(block, ToolUseBlock):
                            print(f"[Tool] {block.name}")
                
                elif isinstance(message, ResultMessage):
                    print(f"\n[完成] 耗时: {message.duration_ms}ms, 轮次: {message.num_turns}")
                    if message.total_cost_usd:
                        print(f"[费用] ${message.total_cost_usd:.4f}")
                    if message.is_error:
                        print(f"[错误] 执行过程中发生错误")
    
    except Exception as e:
        print(f"[ERROR] Agent execution failed: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
    
    print(f"[{datetime.now()}] 完成")


if __name__ == "__main__":
    asyncio.run(main())
