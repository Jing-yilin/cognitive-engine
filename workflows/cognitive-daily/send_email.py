#!/usr/bin/env python3
"""发送认知日报 PDF 邮件

使用 Composio SDK 发送邮件，支持：
- 多个收件人
- PDF 附件
- 可选的 Markdown 附件
- YAML 配置文件

用法:
    python send_email.py <pdf_file> [--date YYYY-MM-DD] [--config email_config.yaml]
    
示例:
    # 发送今日日报
    python send_email.py ../../dailys/daily-2026-01-28.pdf
    
    # 指定日期
    python send_email.py ../../dailys/daily-2026-01-28.pdf --date 2026-01-28
    
    # 使用自定义配置
    python send_email.py ../../dailys/daily-2026-01-28.pdf --config my_config.yaml
"""

import argparse
import sys
from datetime import datetime
from pathlib import Path

import yaml
import smtplib
import os
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.mime.base import MIMEBase
from email import encoders


def load_config(config_file: Path) -> dict:
    """加载邮件配置文件
    
    Args:
        config_file: YAML 配置文件路径
        
    Returns:
        配置字典
    """
    if not config_file.exists():
        raise FileNotFoundError(f"配置文件不存在: {config_file}")
    
    with open(config_file, 'r', encoding='utf-8') as f:
        config = yaml.safe_load(f)
    
    # 验证必需字段
    if 'sender' not in config or 'email' not in config['sender']:
        raise ValueError("配置文件缺少 sender.email 字段")
    if 'recipients' not in config or not config['recipients']:
        raise ValueError("配置文件缺少 recipients 字段或收件人列表为空")
    
    return config


def extract_summary_from_markdown(md_file: Path) -> str:
    """从 Markdown 日报中提取总结部分
    
    Args:
        md_file: Markdown 文件路径
        
    Returns:
        总结部分的文本，如果未找到则返回空字符串
    """
    if not md_file.exists():
        return ""
    
    try:
        content = md_file.read_text(encoding='utf-8')
        
        # 查找 "## 总结" 部分
        lines = content.split('\n')
        summary_lines = []
        in_summary = False
        
        for line in lines:
            if line.strip() == '## 总结':
                in_summary = True
                continue
            elif in_summary:
                # 遇到下一个二级标题，停止
                if line.startswith('## '):
                    break
                # 跳过空行开头的部分
                if line.strip() or summary_lines:
                    summary_lines.append(line)
        
        # 移除尾部的空行
        while summary_lines and not summary_lines[-1].strip():
            summary_lines.pop()
        
        return '\n'.join(summary_lines).strip()
        
    except Exception as e:
        print(f"⚠️  提取总结失败: {e}")
        return ""


def send_daily_email(
    pdf_file: Path,
    config: dict,
    date: str = None,
    markdown_file: Path = None
):
    """发送认知日报邮件
    
    Args:
        pdf_file: PDF 文件路径
        config: 邮件配置字典
        date: 日报日期（YYYY-MM-DD），默认为今天
        markdown_file: 可选的 Markdown 文件路径
    """
    if not pdf_file.exists():
        raise FileNotFoundError(f"PDF 文件不存在: {pdf_file}")
    
    # 默认日期为今天
    if date is None:
        date = datetime.now().strftime("%Y-%m-%d")
    
    # 准备邮件内容
    sender_config = config['sender']
    email_config = config.get('email', {})
    
    subject_template = email_config.get('subject_template', '认知日报 - {date}')
    subject = subject_template.format(date=date)
    
    # 尝试从 Markdown 提取总结
    if markdown_file is None:
        markdown_file = pdf_file.with_suffix('.md')
    
    summary = ""
    if markdown_file and markdown_file.exists():
        summary = extract_summary_from_markdown(markdown_file)
    
    # 构建邮件正文
    body_template = email_config.get('body_template', '请查收附件中的认知日报 PDF。')
    
    # 如果模板中包含 {summary}，则替换；否则使用整个模板
    if '{summary}' in body_template:
        body = body_template.format(date=date, summary=summary)
    else:
        # 兼容旧模板，如果提取到总结，则使用总结
        if summary:
            body = f"你好，\n\n以下是 {date} 的认知日报总结：\n\n{summary}\n\n详细内容请查看附件中的 PDF 文件。\n\n---\n自动生成于认知引擎"
        else:
            body = body_template.format(date=date)
    
    # 收件人
    recipients = config['recipients']
    to_email = recipients[0]  # 主收件人
    cc_emails = recipients[1:] if len(recipients) > 1 else None  # 其他收件人作为 CC
    
    # 准备附件
    attachments = [str(pdf_file.absolute())]
    
    # 检查是否包含 Markdown
    if email_config.get('attach_markdown', False):
        if markdown_file is None:
            # 尝试找到同名的 .md 文件
            markdown_file = pdf_file.with_suffix('.md')
        if markdown_file and markdown_file.exists():
            attachments.append(str(markdown_file.absolute()))
            print(f"📎 包含 Markdown 附件: {markdown_file.name}")
    
    print(f"📧 准备发送邮件")
    print(f"   发件人: {sender_config['email']}")
    print(f"   收件人: {to_email}")
    if cc_emails:
        print(f"   抄送: {', '.join(cc_emails)}")
    print(f"   主题: {subject}")
    print(f"   附件: {', '.join([Path(a).name for a in attachments])}")
    
    # 使用 Gmail SMTP 发送邮件
    try:
        # 获取 App Password（从环境变量或配置）
        app_password = os.getenv('GMAIL_APP_PASSWORD') or sender_config.get('app_password')
        if not app_password:
            raise ValueError("未找到 Gmail App Password，请设置 GMAIL_APP_PASSWORD 环境变量或在配置文件中添加 app_password")
        
        # 创建邮件
        msg = MIMEMultipart()
        msg['From'] = sender_config['email']
        msg['To'] = to_email
        if cc_emails:
            msg['Cc'] = ', '.join(cc_emails)
        msg['Subject'] = subject
        
        # 添加邮件正文
        msg.attach(MIMEText(body, 'plain', 'utf-8'))
        
        # 添加附件
        for attachment_path in attachments:
            filename = Path(attachment_path).name
            with open(attachment_path, 'rb') as f:
                part = MIMEBase('application', 'octet-stream')
                part.set_payload(f.read())
                encoders.encode_base64(part)
                part.add_header('Content-Disposition', f'attachment; filename={filename}')
                msg.attach(part)
        
        print(f"\n🚀 正在通过 Gmail SMTP 发送...")
        
        # 连接 Gmail SMTP 服务器
        with smtplib.SMTP_SSL('smtp.gmail.com', 465) as server:
            server.login(sender_config['email'], app_password)
            
            # 发送邮件
            recipients_list = [to_email]
            if cc_emails:
                recipients_list.extend(cc_emails)
            
            server.sendmail(
                sender_config['email'],
                recipients_list,
                msg.as_string()
            )
        
        print(f"✅ 邮件发送成功!")
        return {"status": "success"}
        
    except Exception as e:
        print(f"❌ 邮件发送失败: {e}", file=sys.stderr)
        import traceback
        traceback.print_exc()
        sys.exit(1)


def main():
    parser = argparse.ArgumentParser(
        description="发送认知日报 PDF 邮件",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  %(prog)s daily-2026-01-28.pdf
  %(prog)s daily-2026-01-28.pdf --date 2026-01-28
  %(prog)s daily-2026-01-28.pdf --config my_config.yaml
        """
    )
    
    parser.add_argument('pdf_file', type=Path, help='PDF 文件路径')
    parser.add_argument('--date', '-d', help='日报日期 (YYYY-MM-DD)，默认为今天')
    parser.add_argument('--config', '-c', type=Path, 
                        default=Path(__file__).parent / 'email_config.yaml',
                        help='配置文件路径（默认: email_config.yaml）')
    parser.add_argument('--markdown', '-m', type=Path, 
                        help='Markdown 文件路径（可选）')
    
    args = parser.parse_args()
    
    try:
        # 加载配置
        print(f"📖 加载配置: {args.config}")
        config = load_config(args.config)
        
        # 发送邮件
        send_daily_email(
            args.pdf_file,
            config,
            args.date,
            args.markdown
        )
        
    except Exception as e:
        print(f"❌ 错误: {e}", file=sys.stderr)
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
