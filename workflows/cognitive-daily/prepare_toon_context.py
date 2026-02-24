#!/usr/bin/env python3
"""
生成认知日报的 TOON Context
- 读取所有数据源
- 智能筛选重要内容
- 生成 TOON 格式
- 标注 markdown 附件路径
"""

import json
from pathlib import Path
from datetime import datetime

PROJECT_ROOT = Path(__file__).parent.parent.parent
DATA_DIR = PROJECT_ROOT / "data"


def prepare_toon_context(date: str) -> str:
    """生成指定日期的 TOON context"""
    
    lines = []
    
    # === Meta 信息 ===
    lines.append("meta:")
    lines.append(f"  date: {date}")
    lines.append(f"  generated_at: {datetime.now().isoformat()}")
    lines.append("  reference_daily: dailys/daily-2026-01-23.md")
    lines.append("")
    
    # === 数据统计 ===
    stats = {}
    
    # === arXiv 论文（表格化）===
    arxiv_file = DATA_DIR / "arxiv" / f"{date}.json"
    if arxiv_file.exists():
        arxiv_data = json.loads(arxiv_file.read_text())[:15]  # 前15篇
        stats["arxiv"] = len(arxiv_data)
        
        if arxiv_data:
            lines.append(f"arxiv[{len(arxiv_data)}]{{title,arxiv_id,authors,abstract,url}}:")
            for paper in arxiv_data:
                title = paper["title"].replace(",", "，")  # 逃逸逗号
                arxiv_id = paper["id"]
                authors = paper.get("author", "")[:100].replace(",", "，")
                abstract = paper["content"][:300].replace(",", "，").replace("\n", " ")
                url = f"https://arxiv.org/abs/{arxiv_id}"
                lines.append(f"  {title},{arxiv_id},{authors},{abstract},{url}")
            lines.append("")
    
    # === GitHub Trending（表格化 + markdown 附件）===
    github_file = DATA_DIR / "github" / f"{date}.json"
    if github_file.exists():
        github_data = json.loads(github_file.read_text())[:20]
        stats["github"] = len(github_data)
        
        if github_data:
            lines.append(f"github[{len(github_data)}]{{name,stars,description,url,readme_file}}:")
            for repo in github_data:
                name = repo["title"]
                stars = repo["score"]
                desc = repo["content"][:150].replace(",", "，").replace("\n", " ")
                url = repo["url"]
                
                # 标注 readme 路径
                readme_path = ""
                if repo.get("has_readme") and repo.get("content_file"):
                    readme_path = f"data/github/{repo['content_file']}"
                
                lines.append(f"  {name},{stars},{desc},{url},{readme_path}")
            lines.append("")
    
    # === Product Hunt（表格化）===
    ph_file = DATA_DIR / "producthunt" / f"{date}.json"
    if ph_file.exists():
        ph_data = json.loads(ph_file.read_text())
        # 只保留有官网的产品，按票数排序
        products = [p for p in ph_data if p.get("raw", {}).get("real_website")]
        products = sorted(products, key=lambda x: x.get("score", 0), reverse=True)[:25]
        stats["producthunt"] = len(products)
        
        if products:
            lines.append(f"producthunt[{len(products)}]{{name,description,votes,website,tags}}:")
            for p in products:
                name = p["title"].replace(",", "，")
                desc = p["content"].split("\n")[0][:120].replace(",", "，")
                votes = p["score"]
                website = p["raw"]["real_website"]
                tags = "|".join(p.get("tags", [])[:3])  # 最多3个标签
                lines.append(f"  {name},{desc},{votes},{website},{tags}")
            lines.append("")
    
    # === HackerNews（表格化 + markdown 附件）===
    hn_file = DATA_DIR / "hackernews" / f"{date}.json"
    if hn_file.exists():
        hn_data = json.loads(hn_file.read_text())[:15]
        stats["hackernews"] = len(hn_data)
        
        if hn_data:
            lines.append(f"hackernews[{len(hn_data)}]{{title,url,points,preview,discussion_file}}:")
            for story in hn_data:
                title = story["title"].replace(",", "，")
                url = story["url"]
                points = story["score"]
                preview = story["content"][:200].replace(",", "，").replace("\n", " ")
                
                discussion_file = ""
                if story.get("has_content"):
                    discussion_file = f"data/hackernews/{story.get('content_file', '')}"
                
                lines.append(f"  {title},{url},{points},{preview},{discussion_file}")
            lines.append("")
    
    # === Reddit（表格化 + markdown 附件）===
    reddit_file = DATA_DIR / "reddit" / f"{date}.json"
    if reddit_file.exists():
        reddit_data = json.loads(reddit_file.read_text())[:15]
        stats["reddit"] = len(reddit_data)
        
        if reddit_data:
            lines.append(f"reddit[{len(reddit_data)}]{{title,subreddit,upvotes,preview,content_file}}:")
            for post in reddit_data:
                title = post["title"].replace(",", "，")
                subreddit = post.get("raw", {}).get("subreddit", "")
                upvotes = post["score"]
                preview = post["content"][:200].replace(",", "，").replace("\n", " ")
                
                content_file = ""
                if post.get("has_content"):
                    content_file = f"data/reddit/{post.get('content_file', '')}"
                
                lines.append(f"  {title},{subreddit},{upvotes},{preview},{content_file}")
            lines.append("")
    
    # === Twitter（表格化）===
    twitter_file = DATA_DIR / "twitter" / f"{date}.json"
    if twitter_file.exists():
        twitter_data = json.loads(twitter_file.read_text())
        tweets = sorted(twitter_data, key=lambda x: x.get("score", 0), reverse=True)[:20]
        stats["twitter"] = len(tweets)
        
        if tweets:
            lines.append(f"twitter[{len(tweets)}]{{author,text,likes,url}}:")
            for tweet in tweets:
                author = tweet["author"]
                text = tweet["title"][:200].replace(",", "，").replace("\n", " ")
                likes = tweet["score"]
                url = tweet["url"]
                lines.append(f"  {author},{text},{likes},{url}")
            lines.append("")
    
    # === YouTube（表格化 + 转录文件）===
    youtube_file = DATA_DIR / "youtube" / f"{date}.json"
    if youtube_file.exists():
        youtube_data = json.loads(youtube_file.read_text())[:10]
        stats["youtube"] = len(youtube_data)
        
        if youtube_data:
            lines.append(f"youtube[{len(youtube_data)}]{{title,video_id,url,transcript_file}}:")
            for video in youtube_data:
                title = video["title"].replace(",", "，")
                video_id = video.get("raw", {}).get("video_id", "")
                url = video["url"]
                
                transcript_file = ""
                if video.get("has_content"):
                    transcript_file = f"data/youtube/{video.get('content_file', '')}"
                
                lines.append(f"  {title},{video_id},{url},{transcript_file}")
            lines.append("")
    
    # === HuggingFace Papers（表格化）===
    hf_file = DATA_DIR / "huggingface" / f"{date}.json"
    if hf_file.exists():
        hf_data = json.loads(hf_file.read_text())[:10]
        stats["huggingface"] = len(hf_data)
        
        if hf_data:
            lines.append(f"huggingface[{len(hf_data)}]{{title,arxiv_id,summary,url}}:")
            for paper in hf_data:
                title = paper["title"].replace(",", "，")
                arxiv_id = paper.get("raw", {}).get("arxiv_id", "")
                summary = paper["content"][:200].replace(",", "，").replace("\n", " ")
                url = f"https://arxiv.org/abs/{arxiv_id}" if arxiv_id else paper["url"]
                lines.append(f"  {title},{arxiv_id},{summary},{url}")
            lines.append("")
    
    # === 数据统计摘要 ===
    lines.insert(4, "data_summary:")
    for source, count in sorted(stats.items()):
        lines.insert(5, f"  {source}: {count}")
    lines.insert(5 + len(stats), "")
    
    return "\n".join(lines)


def main():
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--date", "-d", default=datetime.now().strftime("%Y-%m-%d"))
    args = parser.parse_args()
    
    print(f"生成 {args.date} 的 TOON context...")
    context_toon = prepare_toon_context(args.date)
    
    # 保存到 .tmp 目录
    tmp_dir = PROJECT_ROOT / "workflows/cognitive-daily" / ".tmp"
    tmp_dir.mkdir(exist_ok=True)
    output_file = tmp_dir / f"context-{args.date}.toon"
    output_file.write_text(context_toon, encoding="utf-8")
    
    print(f"✅ Context 已保存到: {output_file}")
    print(f"   大小: {len(context_toon)} 字符")
    print(f"   预估 tokens: ~{len(context_toon) // 4}")


if __name__ == "__main__":
    main()
