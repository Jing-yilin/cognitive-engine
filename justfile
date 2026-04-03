# Default recipe - show help
default:
	@echo "Usage:"
	@echo "  just collect               - 收集所有数据源"
	@echo "  just daily                 - 收集数据并生成今日日期文件名"
	@echo "  just generate-daily        - 生成今日认知日报（Markdown）"
	@echo "  just generate-daily-pdf    - 生成今日认知日报并转换为 PDF"
	@echo "  just generate-daily-email  - 生成日报、转PDF、发送邮件（完整流程）"
	@echo "  just generate-daily-date DATE - 生成指定日期的认知日报 (例: just generate-daily-date 2026-02-02)"
	@echo "  just md-to-pdf             - 将最新日报转换为 PDF"
	@echo "  just send-email            - 发送最新日报 PDF 邮件"
	@echo "  just clean                 - 清理临时文件"
	@echo ""
	@echo "提示: 运行 'just --list' 查看所有可用命令"

# 收集所有数据
collect:
	uv run cognitive-engine

# 收集数据（带日期标记）
daily:
	@echo "=== 开始收集 $$(date +%Y-%m-%d) 的数据 ==="
	uv run cognitive-engine
	@echo "=== 收集完成 ==="

# 准备 TOON context
prepare-context:
	@echo "=== 准备 TOON context ==="
	uv run python workflows/cognitive-daily/prepare_toon_context.py

# 准备指定日期的 context
prepare-context-date DATE:
	@echo "=== 准备 {{DATE}} 的 TOON context ==="
	uv run python workflows/cognitive-daily/prepare_toon_context.py --date {{DATE}}

# 生成今日认知日报
generate-daily:
	#!/usr/bin/env sh
	echo "=== 生成今日认知日报 ==="
	if [ -f .env ]; then
		export $(cat .env | grep -v '^#' | xargs)
	fi
	just prepare-context
	echo ""
	uv run python workflows/cognitive-daily/main_agent.py

# 生成指定日期的认知日报 (参数: DATE 格式 YYYY-MM-DD)
generate-daily-date DATE:
	#!/usr/bin/env sh
	echo "=== 生成 {{DATE}} 认知日报 ==="
	if [ -f .env ]; then
		export $(cat .env | grep -v '^#' | xargs)
	fi
	just prepare-context-date {{DATE}}
	echo ""
	uv run python workflows/cognitive-daily/main_agent.py --date {{DATE}}
# 生成今日认知日报并转换为 PDF
generate-daily-pdf:
	#!/usr/bin/env sh
	echo "=== 生成今日认知日报（Markdown + PDF）==="
	uv run python workflows/cognitive-daily/main_agent.py
	echo ""
	echo "=== 转换为 PDF ==="
	uv run python workflows/cognitive-daily/md_to_pdf.py dailys/daily-$(date +%Y-%m-%d).md

# 将最新日报转换为 PDF
md-to-pdf:
	#!/usr/bin/env sh
	echo "=== 转换最新日报为 PDF ==="
	latest=$(ls -t dailys/daily-*.md 2>/dev/null | head -n1)
	if [ -z "$latest" ]; then
		echo "❌ 未找到日报文件"
		exit 1
	fi
	echo "📄 文件: $latest"
	uv run python workflows/cognitive-daily/md_to_pdf.py $latest

# 发送最新日报 PDF 邮件
send-email:
	#!/usr/bin/env sh
	echo "=== 发送最新日报邮件 ==="
	if [ -f .env ]; then
		export $(cat .env | grep -v '^#' | xargs)
	fi
	latest_pdf=$(ls -t dailys/daily-*.pdf 2>/dev/null | head -n1)
	if [ -z "$latest_pdf" ]; then
		echo "❌ 未找到 PDF 文件，请先运行 just md-to-pdf"
		exit 1
	fi
	echo "📧 准备发送: $latest_pdf"
	date=$(basename $latest_pdf .pdf | sed 's/daily-//')
	uv run python workflows/cognitive-daily/send_email.py $latest_pdf --date $date

# 生成日报并发送邮件（完整流程）
generate-daily-email:
	#!/usr/bin/env sh
	echo "=== 完整流程：生成日报 → 转 PDF → 发送邮件 ==="
	if [ -f .env ]; then
		export $(cat .env | grep -v '^#' | xargs)
	fi
	uv run python workflows/cognitive-daily/main_agent.py
	echo ""
	echo "=== 转换为 PDF ==="
	uv run python workflows/cognitive-daily/md_to_pdf.py dailys/daily-$(date +%Y-%m-%d).md
	echo ""
	echo "=== 发送邮件 ==="
	uv run python workflows/cognitive-daily/send_email.py dailys/daily-$(date +%Y-%m-%d).pdf --date $(date +%Y-%m-%d)

# 运行全部完整流程,收集数据->构建toon context->生成日报->转换为PDF->发送邮件
run-all:
	@echo "=== 运行全部完整流程 ==="
	@just collect
	@just prepare-context
	@just generate-daily-pdf
	@just send-email
	@echo "=== 运行完成 ==="

# 生成指定日期的认知日报并转换为 PDF
generate-daily-pdf-date DATE:
	#!/usr/bin/env sh
	echo "=== 生成 {{DATE}} 认知日报（Markdown + PDF）==="
	if [ -f .env ]; then
		export $(cat .env | grep -v '^#' | xargs)
	fi
	uv run python workflows/cognitive-daily/main_agent.py --date {{DATE}}
	echo ""
	echo "=== 转换为 PDF ==="
	uv run python workflows/cognitive-daily/md_to_pdf.py dailys/daily-{{DATE}}.md

# 发送指定日期的日报 PDF 邮件
send-email-date DATE:
	#!/usr/bin/env sh
	echo "=== 发送 {{DATE}} 日报邮件 ==="
	if [ -f .env ]; then
		export $(cat .env | grep -v '^#' | xargs)
	fi
	uv run python workflows/cognitive-daily/send_email.py dailys/daily-{{DATE}}.pdf --date {{DATE}}

# 运行全部完整流程
run-all-date DATE:
	@echo "=== 运行全部完整流程 ==="
	@just collect
	@just prepare-context-date {{DATE}}
	@just generate-daily-date {{DATE}}
	@just generate-daily-pdf-date {{DATE}}
	@just send-email-date {{DATE}}
	@echo "=== 运行完成 ==="

# 清理临时文件
clean:
	@echo "清理临时文件..."
	@rm -rf workflows/cognitive-daily/.tmp/*.toon
	@echo "✅ 已清理 TOON context 临时文件"
