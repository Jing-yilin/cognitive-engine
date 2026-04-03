#!/usr/bin/env python3
"""Markdown 转 PDF 工具

使用 Chrome 无头打印将 Markdown 文件转换为 PDF，完美支持中文字体。

用法:
    python md_to_pdf.py <markdown_file> [output_pdf] [--css <css_file>]
    
示例:
    # 使用默认样式
    python md_to_pdf.py ../../dailys/daily-2026-01-28.md
    
    # 指定输出文件
    python md_to_pdf.py ../../dailys/daily-2026-01-28.md output.pdf
    
    # 使用自定义 CSS
    python md_to_pdf.py ../../dailys/daily-2026-01-28.md --css css/custom.css
"""

import os
import shutil
import sys
import subprocess
import tempfile
from pathlib import Path
from markdown import markdown

# 当前脚本目录
SCRIPT_DIR = Path(__file__).parent
DEFAULT_CSS_DIR = SCRIPT_DIR / 'css'
DEFAULT_CSS_FILE = DEFAULT_CSS_DIR / 'default.css'


def _find_chrome() -> str:
    """Find Chrome/Chromium binary. Configurable via CHROME_BIN env var."""
    if env_bin := os.environ.get("CHROME_BIN"):
        return env_bin
    if sys.platform == "darwin":
        return "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
    return (
        shutil.which("chromium")
        or shutil.which("chromium-browser")
        or shutil.which("google-chrome")
        or "chromium"
    )


def md_to_pdf(md_file: Path, pdf_file: Path, css_file: Path | None = None):
    """将 Markdown 文件转换为 PDF
    
    Args:
        md_file: Markdown 文件路径
        pdf_file: 输出 PDF 文件路径
        css_file: 自定义 CSS 文件路径（可选）
    """
    if not md_file.exists():
        raise FileNotFoundError(f"Markdown 文件不存在: {md_file}")
    
    # 读取 markdown
    print(f"📄 读取文件: {md_file}")
    md_content = md_file.read_text(encoding='utf-8')
    
    # 转换为 HTML
    print("🔄 转换 Markdown → HTML")
    html_content = markdown(
        md_content,
        extensions=[
            'tables',           # 表格支持
            'fenced_code',      # 代码块支持
            'codehilite',       # 代码高亮
            'nl2br',            # 换行转 <br>
            'sane_lists',       # 更好的列表支持
        ]
    )
    
    # 读取 CSS 内容
    css_content = ""
    if css_file:
        if not css_file.exists():
            raise FileNotFoundError(f"CSS 文件不存在: {css_file}")
        print(f"🎨 使用自定义样式: {css_file}")
        css_content = css_file.read_text(encoding='utf-8')
    else:
        if DEFAULT_CSS_FILE.exists():
            print(f"🎨 使用默认样式: {DEFAULT_CSS_FILE}")
            css_content = DEFAULT_CSS_FILE.read_text(encoding='utf-8')
        else:
            print("⚠️  未找到默认样式文件")
    
    # 完整的 HTML 文档（CSS 嵌入）
    full_html = f'''<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="utf-8">
    <title>{md_file.stem}</title>
    <style>
{css_content}
    </style>
</head>
<body>
{html_content}
</body>
</html>'''
    
    # 写入临时 HTML 文件（放在输出目录旁边，避免 snap 沙箱无法读取 /tmp）
    tmp_html_path = str(pdf_file.absolute().with_suffix('.tmp.html'))
    Path(tmp_html_path).write_text(full_html, encoding='utf-8')

    try:
        # 使用 Chrome 无头打印生成 PDF
        print(f"📝 生成 PDF: {pdf_file}")
        chrome_cmd = [
            _find_chrome(),
            '--headless',
            '--disable-gpu',
            '--no-sandbox',
            '--print-to-pdf=' + str(pdf_file.absolute()),
            '--no-pdf-header-footer',
            '--print-to-pdf-no-header',
            tmp_html_path
        ]
        
        result = subprocess.run(
            chrome_cmd,
            capture_output=True,
            text=True,
            timeout=60
        )
        
        if result.returncode != 0:
            raise RuntimeError(f"Chrome 打印失败: {result.stderr}")
            
    finally:
        # 删除临时文件
        Path(tmp_html_path).unlink(missing_ok=True)
    
    # 输出结果
    file_size = pdf_file.stat().st_size
    if file_size < 1024:
        size_str = f"{file_size} B"
    elif file_size < 1024 * 1024:
        size_str = f"{file_size / 1024:.2f} KB"
    else:
        size_str = f"{file_size / (1024 * 1024):.2f} MB"
    
    print(f"✅ 转换成功!")
    print(f"   文件: {pdf_file}")
    print(f"   大小: {size_str}")


def main():
    import argparse
    
    parser = argparse.ArgumentParser(
        description="Markdown 转 PDF 工具",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  %(prog)s daily.md                          # 使用默认样式
  %(prog)s daily.md output.pdf               # 指定输出文件
  %(prog)s daily.md --css css/custom.css     # 使用自定义 CSS
        """
    )
    
    parser.add_argument('md_file', type=Path, help='Markdown 文件路径')
    parser.add_argument('pdf_file', type=Path, nargs='?', help='输出 PDF 文件路径（可选）')
    parser.add_argument('--css', type=Path, help='自定义 CSS 文件路径')
    
    args = parser.parse_args()
    
    # 输出文件默认与输入文件同名
    if args.pdf_file is None:
        args.pdf_file = args.md_file.with_suffix('.pdf')
    
    try:
        md_to_pdf(args.md_file, args.pdf_file, args.css)
    except Exception as e:
        print(f"❌ 转换失败: {e}", file=sys.stderr)
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
