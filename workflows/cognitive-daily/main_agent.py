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

# 简化的 System Prompt
SIMPLIFIED_SYSTEM_PROMPT = """你是认知日报生成助手，负责生成中文 AI 领域认知日报。

## 数据说明

数据包括：
- **arxiv**: 论文（标题、arXiv ID、摘要）
- **github**: 项目（名称、stars、描述、URL、readme_file 路径）
- **producthunt**: 产品（名称、投票、官网、标签）
- **hackernews**: 讨论（标题、点数、discussion_file 路径）
- **reddit**: 帖子（标题、upvotes、content_file 路径）
- **twitter**: 推文
- **youtube**: 视频（transcript_file 路径）

## Markdown 附件

对于标注了文件路径的项目（如 `readme_file`、`discussion_file`），你可以：
1. 使用 `Read` 工具读取这些 markdown 文件

## 工作流程（5-8 轮）

### 阶段 1: 理解格式（1 轮）
1. 调用 `read_reference_daily({"reference_date": "2026-01-23"})` 了解格式

### 阶段 2: 可选深入阅读（0-3 轮）
2. 从 TOON context 中识别重要或热门的项目
3. 使用 `Read` 读取它们的 markdown 文件
   - 例：Read(data/github/content/github_KeygraphHQ_shannon.md)

### 阶段 3: 生成日报（1 轮）
4. 基于 TOON context（+ 可选的详细内容）生成完整日报
5. 调用 `save_daily_report({"date": "...", "content": "..."})`

## 格式要求

严格参考 `dailys/daily-2026-01-23.md`：
- **总结**（3-4段）：趋势分析
- **新产品**：分类表格，链接到官网
- **新研究**（7-8篇）：论文标题 + arXiv 链接 + 要点
- **新认知**（10-11个）：引用 + 来源链接
- **值得关注的公司/人物**：深度介绍
- **建议尝试的资源**
- **行业动态**

## 链接原则

- ✅ **正确**：arxiv.org、github.com、产品官网
- ❌ **禁止**：producthunt.com/products/*、reddit.com/r/*/comments/*

## 可用工具

1. **read_reference_daily** - 读取参考日报
2. **save_daily_report** - 保存日报
3. **Read** (内置) - 读取 markdown 附件（仅重要项目）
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

参考格式：dailys/daily-2026-01-23.md

确保所有链接都是原始资源（GitHub、arXiv、产品官网），不要使用二手平台链接。

对于标注了 markdown 文件路径的重要项目（readme_file、discussion_file 等），你可以使用 Read 工具读取详细内容（限 2-3 个最重要的）。

## 数据 Context (TOON 格式)

```toon
{context_toon}
```
"""
    
    # Auth: prefer CLAUDE_CODE_OAUTH_TOKEN, fallback to ANTHROPIC_API_KEY
    agent_env = {}
    if oauth_token := os.environ.get("CLAUDE_CODE_OAUTH_TOKEN"):
        agent_env["CLAUDE_CODE_OAUTH_TOKEN"] = oauth_token
        print("[INFO] Using CLAUDE_CODE_OAUTH_TOKEN for authentication")
    elif api_key := os.environ.get("ANTHROPIC_API_KEY"):
        agent_env["ANTHROPIC_API_KEY"] = api_key
        print("[INFO] Using ANTHROPIC_API_KEY for authentication")
    else:
        print("[WARN] No CLAUDE_CODE_OAUTH_TOKEN or ANTHROPIC_API_KEY found in environment")

    options = ClaudeAgentOptions(
        system_prompt=SIMPLIFIED_SYSTEM_PROMPT,
        mcp_servers={"tools": cognitive_daily_tools},
        allowed_tools=[
            "mcp__tools__read_reference_daily",
            "mcp__tools__save_daily_report",
            "Read",  # 用于读取 markdown 附件
        ],
        permission_mode="acceptEdits",
        max_turns=15,  # 从 60 降到 15
        env=agent_env,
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
