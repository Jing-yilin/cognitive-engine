.PHONY: collect daily clean help

# 默认目标
help:
	@echo "Usage:"
	@echo "  make collect  - 收集所有数据源"
	@echo "  make daily    - 收集数据并生成今日日期文件名"
	@echo "  make clean    - 清理临时文件"

# 收集所有数据
collect:
	uv run cognitive-engine

# 收集数据（带日期标记）
daily:
	@echo "=== 开始收集 $$(date +%Y-%m-%d) 的数据 ==="
	uv run cognitive-engine
	@echo "=== 收集完成 ==="
