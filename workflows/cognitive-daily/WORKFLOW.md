# 认知日报生成工作流

每天自动从多个数据源生成中文 AI 领域认知日报。

## 架构

使用 **Claude Agent SDK** 实现，让 AI Agent 自主决定处理流程。

```
workflows/cognitive-daily/
├── WORKFLOW.md      - 本文档
├── main_agent.py    - Agent 入口，配置 system prompt
├── tools.py         - MCP Tools 定义（5个工具）
├── md_to_pdf.py     - Markdown 转 PDF 工具
└── css/             - PDF 样式配置
    ├── default.css  - 默认样式
    └── README.md    - 样式定制指南
```

## 功能

1. 读取参考日报了解格式（daily-2026-01-23.md）
2. 从 8 个数据源收集最新数据（arxiv, huggingface, github, producthunt, hackernews, reddit, twitter, youtube）
3. 对重要内容读取详细信息（github README, hackernews 评论, reddit 帖子等）
4. 提取原始资源链接（产品官网、GitHub、arXiv，不使用二手平台链接）
5. 生成结构化的 Markdown 日报
6. 保存到 dailys/ 目录
7. 将 Markdown 日报转换为精美的 PDF（可选）
8. 自动发送 PDF 日报到指定邮箱（可选）

## 数据源

### 有详细内容的数据源（有 content/ 目录）
- **github**: 完整 README
- **hackernews**: 文章内容 + 评论
- **reddit**: 帖子完整内容 + 讨论
- **rss**: 文章全文
- **twitter**: 推文详情
- **youtube**: 完整视频转录

### 仅索引的数据源
- **arxiv**: 论文元数据
- **huggingface**: 论文元数据
- **producthunt**: 产品元数据

## 运行

```bash
# 方式 1：直接运行（生成今日日报）
cd ~/Developer/cognitive-engine
uv run python workflows/cognitive-daily/main_agent.py

# 方式 2：指定日期
uv run python workflows/cognitive-daily/main_agent.py --date 2026-01-26

# 方式 3：使用 Makefile
make generate-daily

# 方式 4：生成日报并转换为 PDF
make generate-daily-pdf

# 方式 5：完整流程（生成日报 + 转 PDF + 发送邮件）
make generate-daily-email
```

## Markdown 转 PDF

使用 WeasyPrint 将 Markdown 日报转换为精美的 PDF。

### 安装依赖

```bash
# 安装系统库（仅首次需要）
brew install pango gdk-pixbuf libffi

# Python 依赖已在 pyproject.toml 中
```

### 基本用法

```bash
# 使用默认样式
cd workflows/cognitive-daily
uv run python md_to_pdf.py ../../dailys/daily-2026-01-28.md

# 指定输出文件
uv run python md_to_pdf.py ../../dailys/daily-2026-01-28.md output.pdf

# 使用自定义样式
uv run python md_to_pdf.py ../../dailys/daily-2026-01-28.md --css css/custom.css
```

### 自定义样式

1. **复制默认样式**
   ```bash
   cd workflows/cognitive-daily/css
   cp default.css custom.css
   ```

2. **修改样式**（例如）
   ```css
   /* 改变主题色 */
   #3498db → #27ae60  /* 蓝色改为绿色 */
   
   /* 调整字体大小 */
   body { font-size: 11pt; }
   
   /* 修改页边距 */
   @page { margin: 3cm 2cm; }
   ```

3. **使用自定义样式**
   ```bash
   python md_to_pdf.py ../../dailys/daily-2026-01-28.md --css css/custom.css
   ```

查看 `css/README.md` 了解更多定制选项。

### PDF 特性

- ✅ 中文字体支持（PingFang SC）
- ✅ 精美表格样式（渐变色表头、斑马纹）
- ✅ 代码高亮
- ✅ 链接保留（可点击）
- ✅ 页眉页脚（标题、页码）
- ✅ 分页优化（避免标题孤立）
- ✅ 自定义样式支持

### 故障排查

如果遇到 `cannot load library 'libgobject-2.0-0'` 错误：

```bash
# 确保已安装系统库
brew install pango gdk-pixbuf libffi

# 设置环境变量（脚本已自动处理）
export DYLD_LIBRARY_PATH=/opt/homebrew/lib:$DYLD_LIBRARY_PATH
```

## 邮件发送

使用 Composio SDK 自动发送 PDF 日报到指定邮箱。

### 前置条件

1. **安装 Composio CLI** (首次使用)
   ```bash
   pip install composio-core
   composio login  # 登录 Composio 账号
   ```

2. **连接 Gmail 账号**
   ```bash
   composio add gmail  # 按提示完成 OAuth 授权
   ```

### 配置邮件

编辑 `workflows/cognitive-daily/email_config.yaml`：

```yaml
# 发件人配置
sender:
  email: yilin.jing.uk@gmail.com
  account: personal  # Composio 账号名称

# 收件人配置（支持多个）
recipients:
  - yilin.jing.uk@gmail.com
  - other@example.com

# 邮件内容配置
email:
  subject_template: "认知日报 - {date}"
  
  # 邮件正文模板
  # 支持变量：
  #   {date} - 日报日期
  #   {summary} - 自动从 Markdown 提取的总结部分
  body_template: |
    你好，
    
    以下是 {date} 的认知日报总结：
    
    {summary}
    
    详细内容请查看附件中的 PDF 文件。
  
  # 是否包含 Markdown 版本作为附件
  attach_markdown: false
```

### 使用方法

```bash
# 发送最新的 PDF 日报
make send-email

# 完整流程（生成 + 转 PDF + 发送邮件）
make generate-daily-email

# 手动指定文件和日期
cd workflows/cognitive-daily
uv run python send_email.py ../../dailys/daily-2026-01-28.pdf --date 2026-01-28
```

### 邮件特性

- ✅ 支持多个收件人（第一个为主收件人，其他为抄送）
- ✅ PDF 作为附件发送
- ✅ **自动提取日报总结作为邮件正文**
- ✅ 可选包含 Markdown 源文件
- ✅ 自定义邮件主题和正文模板
- ✅ 使用 Composio SDK，支持 Gmail 官方 API

### 故障排查

如果邮件发送失败：

```bash
# 1. 检查 Composio 连接状态
composio apps

# 2. 重新授权 Gmail
composio add gmail --force

# 3. 查看日志
# 检查脚本输出的错误信息
```

## MCP Tools

| 工具 | 功能 |
|-----|------|
| `read_reference_daily` | 读取参考日报了解格式 |
| `read_latest_data` | 读取数据源最新数据（JSON 索引）|
| `read_content_file` | 读取详细内容（content/ 目录）|
| `extract_original_links` | 提取原始资源链接 |
| `save_daily_report` | 保存日报到 dailys/ 目录 |

## 内置工具

- `WebSearch` - 查找原始链接（产品官网、GitHub等）
- `WebFetch` - 获取网页内容

## 日报结构

1. **总结**：3-4段，概括当日焦点
2. **新产品**：分类表格（AI 开发工具、生产力工具等）
3. **新研究**：7-8篇重点论文，带详细说明和项目链接
4. **新认知**：10-11个关键洞察，分类（AI Agent、行业趋势、工程实践等）
5. **值得关注的公司/人物**：融资、研究者、创业团队
6. **建议尝试的资源**：必读论文、必看视频、必试工具
7. **行业动态**：简短新闻列表

## 链接原则

- ✅ **正确**：arxiv.org, github.com, 产品官网, 项目主页
- ❌ **禁止**：producthunt.com/products/*, huggingface.co/papers/*, reddit.com/r/*/comments/*

所有链接必须是原始资源，不使用二手平台链接。

## 环境变量

- `ANTHROPIC_API_KEY`: Claude API（Agent SDK）

## 依赖

- Python 3.12+
- uv（包管理）
- claude-agent-sdk
- 其他依赖见 pyproject.toml

## 输出文件

- `dailys/daily-YYYY-MM-DD.md`: 生成的日报

## 费用估算

- 数据读取（8个数据源）：~$0.20
- 内容文件读取（~20-30 个）：~$0.15
- 链接提取和搜索：~$0.15-0.25
- 内容生成：~$0.20
- **总计**：~$0.70-0.80/日报

## 工作流程

1. **阶段 1**：读取参考日报了解格式（1-2 轮）
2. **阶段 2**：收集所有数据源数据（15-20 轮）
3. **阶段 3**：读取重要内容的详细信息（10-15 轮）
4. **阶段 4**：提取原始资源链接（10-15 轮）
5. **阶段 5**：生成日报内容（5-10 轮）
6. **阶段 6**：保存日报（1 轮）

## 注意事项

- Agent 会自主决定读取哪些 content 文件（基于分数、标题等）
- 对于 Product Hunt 产品，自动提取 real_website 字段
- 对于 HuggingFace 论文，自动转换为 arxiv.org 链接
- 对于 Reddit 帖子，从内容中提取 GitHub 链接
- 生成的日报格式严格参考 daily-2026-01-23.md
