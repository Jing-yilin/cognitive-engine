#!/usr/bin/env python3
"""
MCP Tools for 认知日报生成工作流
"""

from claude_agent_sdk import tool, create_sdk_mcp_server
from pathlib import Path
import json
from datetime import datetime

PROJECT_ROOT = Path(__file__).parent.parent.parent


@tool(
    "read_reference_daily",
    "读取参考日报了解格式",
    {"reference_date": str}
)
async def read_reference_daily(args: dict) -> dict:
    """读取参考日报了解格式
    参数：reference_date (str, 可选): 参考日报日期，默认 "2026-01-23"
    """
    ref_date = args.get("reference_date", "2026-01-23")
    daily_path = PROJECT_ROOT / "dailys" / f"daily-{ref_date}.md"
    
    if not daily_path.exists():
        return {"content": [{"type": "text", "text": f"参考日报不存在: {daily_path}"}], "is_error": True}
    
    content = daily_path.read_text(encoding="utf-8")
    return {"content": [{"type": "text", "text": content}]}


@tool(
    "read_latest_data",
    "读取指定数据源的最新数据文件",
    {"source": str, "date": str, "limit": int}
)
async def read_latest_data(args: dict) -> dict:
    """读取指定数据源的最新数据文件
    参数：
      - source (str): arxiv|github|hackernews|huggingface|producthunt|reddit|twitter|youtube|rss
      - date (str, 可选): YYYY-MM-DD，默认最新文件
      - limit (int, 可选): 返回的条目数限制，默认 100
    """
    source = args["source"]
    date = args.get("date")
    limit = args.get("limit", 100)
    
    data_dir = PROJECT_ROOT / "data" / source
    
    if date:
        json_file = data_dir / f"{date}.json"
    else:
        # 找最新的 JSON 文件
        json_files = sorted(data_dir.glob("2026-*.json"), reverse=True)
        if not json_files:
            return {"content": [{"type": "text", "text": f"无数据文件: {data_dir}"}], "is_error": True}
        json_file = json_files[0]
    
    if not json_file.exists():
        return {"content": [{"type": "text", "text": f"文件不存在: {json_file}"}], "is_error": True}
    
    data = json.loads(json_file.read_text(encoding="utf-8"))
    
    # 限制返回数量
    if isinstance(data, list):
        data = data[:limit]
    
    return {
        "content": [{
            "type": "text",
            "text": json.dumps({
                "source": source,
                "file": json_file.name,
                "count": len(data) if isinstance(data, list) else 1,
                "data": data
            }, ensure_ascii=False, indent=2)
        }]
    }


@tool(
    "read_content_file",
    "读取 content/ 目录下的详细内容（适用于 github, hackernews, reddit, rss, twitter, youtube）",
    {"source": str, "file_id": str}
)
async def read_content_file(args: dict) -> dict:
    """读取 content/ 目录下的详细内容
    
    适用数据源：github, hackernews, reddit, rss, twitter, youtube
    
    参数：
      - source (str): 数据源名称
      - file_id (str): 内容文件名（含或不含 .md 扩展名）
                      例如：hackernews_46760099 或 reddit_1qmuttr.md
    """
    source = args["source"]
    file_id = args["file_id"]
    
    content_dir = PROJECT_ROOT / "data" / source / "content"
    
    # 尝试带 .md 扩展名
    if not file_id.endswith('.md'):
        content_file = content_dir / f"{file_id}.md"
    else:
        content_file = content_dir / file_id
    
    if not content_file.exists():
        return {"content": [{"type": "text", "text": f"内容文件不存在: {content_file}"}], "is_error": True}
    
    content = content_file.read_text(encoding="utf-8")
    
    # 如果内容太长，截断
    max_length = 10000
    if len(content) > max_length:
        content = content[:max_length] + f"\n\n... (内容已截断，总长度: {len(content)} 字符)"
    
    return {"content": [{"type": "text", "text": content}]}


@tool(
    "extract_original_links",
    "从数据项中提取原始资源链接",
    {"item_type": str, "item_data": dict}
)
async def extract_original_links(args: dict) -> dict:
    """从数据项中提取原始资源链接
    参数：
      - item_type (str): producthunt_product | reddit_post | huggingface_paper
      - item_data (dict): 原始数据项
    
    返回: {"original_url": str, "source_type": str}
    """
    item_type = args["item_type"]
    item_data = args["item_data"]
    
    original_url = None
    source_type = "unknown"
    
    if item_type == "producthunt_product":
        # Product Hunt: 提取 real_website
        if "raw" in item_data and "real_website" in item_data["raw"]:
            original_url = item_data["raw"]["real_website"]
            source_type = "product_website"
    
    elif item_type == "huggingface_paper":
        # HuggingFace: 转换为 arxiv URL
        if "raw" in item_data and "arxiv_id" in item_data["raw"]:
            arxiv_id = item_data["raw"]["arxiv_id"]
            original_url = f"https://arxiv.org/abs/{arxiv_id}"
            source_type = "arxiv_paper"
    
    elif item_type == "reddit_post":
        # Reddit: 需要从 content_file 中提取
        if "content_file" in item_data:
            source_type = "needs_content_file_parsing"
    
    if original_url:
        return {
            "content": [{
                "type": "text",
                "text": json.dumps({
                    "original_url": original_url,
                    "source_type": source_type
                }, ensure_ascii=False)
            }]
        }
    else:
        return {
            "content": [{
                "type": "text",
                "text": json.dumps({
                    "message": "未找到原始链接",
                    "source_type": source_type
                }, ensure_ascii=False)
            }]
        }


@tool(
    "save_daily_report",
    "保存生成的日报到 dailys/ 目录",
    {"date": str, "content": str}
)
async def save_daily_report(args: dict) -> dict:
    """保存生成的日报到 dailys/ 目录
    参数：
      - date (str): YYYY-MM-DD
      - content (str): Markdown 内容
    """
    date = args["date"]
    content = args["content"]
    
    dailys_dir = PROJECT_ROOT / "dailys"
    dailys_dir.mkdir(exist_ok=True)
    
    daily_file = dailys_dir / f"daily-{date}.md"
    daily_file.write_text(content, encoding="utf-8")
    
    return {
        "content": [{
            "type": "text",
            "text": f"✅ 日报已保存到: {daily_file}"
        }]
    }


# 创建 MCP Server
cognitive_daily_tools = create_sdk_mcp_server(
    "cognitive-daily-tools",
    tools=[
        read_reference_daily,
        read_latest_data,
        read_content_file,
        extract_original_links,
        save_daily_report,
    ]
)
