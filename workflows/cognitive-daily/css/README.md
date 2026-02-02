# CSS 样式配置

这个目录包含 Markdown 转 PDF 的样式文件。

## 文件说明

- **default.css** - 默认样式，Hacker News 风格（橙色主题，极简设计）⭐
- **default-blue.css** - 商务风格（蓝色主题，渐变表头）
- **hackernews.css** - Hacker News 风格（与 default.css 相同）
- **custom.css** - 你可以复制任意样式文件创建自定义样式

## 使用方法

### 使用默认样式（Hacker News 风格）
```bash
python md_to_pdf.py ../../dailys/daily-2026-01-28.md
# 或明确指定
python md_to_pdf.py ../../dailys/daily-2026-01-28.md --css css/hackernews.css
```

### 使用蓝色商务风格
```bash
python md_to_pdf.py ../../dailys/daily-2026-01-28.md --css css/default-blue.css
```

### 创建自定义样式
```bash
# 1. 复制一个基础样式
cp default.css custom.css
# 或
cp hackernews.css custom.css

# 2. 修改 custom.css（例如改变颜色、字体大小等）

# 3. 使用自定义样式
python md_to_pdf.py ../../dailys/daily-2026-01-28.md --css css/custom.css
```

## 样式定制指南

### 修改颜色主题

在 CSS 文件中搜索颜色代码并替换：

```css
/* 主题色：蓝色 → 绿色 */
#3498db → #27ae60   /* 主要强调色 */
#2980b9 → #229954   /* 深色变体 */
#e8f4f8 → #e8f8f5   /* 浅色背景 */
```

### 修改字体大小

```css
body {
    font-size: 10.5pt;  /* 改为 11pt 或 12pt */
}

h1 { font-size: 22pt; }  /* 一级标题 */
h2 { font-size: 16pt; }  /* 二级标题 */
```

### 修改页边距

```css
@page {
    margin: 2.5cm 2cm;  /* 上下 2.5cm，左右 2cm */
}
```

### 修改表格样式

```css
th {
    background: #34495e;  /* 深灰色表头 */
    color: white;
}

tr:nth-child(even) {
    background-color: #ecf0f1;  /* 斑马纹颜色 */
}
```

### 添加水印（实验性）

```css
@page {
    background: url('watermark.png') no-repeat center center;
    background-size: 50%;
}
```

## 预设风格对比

| 风格 | 主题色 | 特点 | 适用场景 |
|------|--------|------|----------|
| **default.css** ⭐ | 橙色 (#ff6600) | 极简紧凑，HN 经典风格 | 技术文档、个人笔记（默认） |
| **default-blue.css** | 蓝色 (#3498db) | 精美商务，渐变表头，现代设计 | 正式文档、商务报告 |
| **hackernews.css** | 橙色 (#ff6600) | 与 default.css 相同 | 技术文档、个人笔记 |

## 常见定制示例

### 极简风格
```css
/* 去掉所有颜色装饰 */
h1, h2 { border: none; color: #000; }
table th { background: #f0f0f0; color: #000; }
```

### 护眼风格
```css
body {
    background-color: #f5f5dc;  /* 米黄色背景 */
    color: #2c2c2c;
}
```

### 紧凑打印风格
```css
body { font-size: 9pt; line-height: 1.5; }
@page { margin: 1.5cm 1cm; }
p { margin: 4px 0; }
```

### GitHub 风格
```css
/* 基于 hackernews.css 修改 */
h1 { background-color: #24292e; }
h2 { border-bottom: 1px solid #eaecef; }
a { color: #0366d6; }
code { background-color: rgba(27,31,35,.05); }
```

## WeasyPrint CSS 支持

WeasyPrint 支持大部分 CSS 2.1 和部分 CSS 3 特性：

✅ **支持**:
- 基础样式（颜色、字体、边距等）
- Flexbox 布局
- 表格样式
- 分页控制（`page-break-*`）
- `@page` 规则（页眉页脚）
- 渐变色（`linear-gradient`）

❌ **不支持**:
- JavaScript
- 动画（`@keyframes`）
- Grid 布局
- 某些高级 CSS 3 特性

更多信息：https://doc.courtbouillon.org/weasyprint/stable/features.html

## 调试技巧

1. **先转 HTML 查看效果**
   ```python
   from markdown import markdown
   html = markdown(md_content)
   with open('preview.html', 'w') as f:
       f.write(html)
   ```

2. **使用浏览器开发者工具**
   - 在浏览器中打开 HTML 文件
   - 使用开发者工具调整样式
   - 复制满意的样式到 CSS 文件

3. **增量调整**
   - 每次只修改一小部分
   - 立即生成 PDF 查看效果
   - 避免大量修改后难以定位问题
