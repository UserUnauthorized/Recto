# 2026-12-20　讲义方框与数学排版

## 公开入口

- `reference` 样式识别顶层 `statement`，编号和公式位置随源稿保留。LuaLaTeX 复用已有的 `framed`，Word 使用可编辑的段落边框。未新增运行依赖。
- 从[学习笔记样张](../../study-notes/validation/2026-12-20-statement-layout.md)运行 `export.py --style reference --formats tex,pdf,docx`。Pandoc 3.9.0.2、LuaLaTeX 1.24.0、latexmk 4.89，数学字体以 New Computer Modern Math 替代 Cambria Math。末轮 `--verify-report` 通过。从交付目录另行编译，两页以长边 1230 像素渲染后与交付 PDF 逐页相同。
- 在 PDF 与 Word 中检查主标题、框题、行间公式和框外短证。Word 标题文字 22 pt 加粗，框题 14.5 pt 加粗，框内正文 12 pt。37 个原生数学对象中有 8 个行间公式。逐页查看 LibreOffice 渲染的两页，未测试原生 Microsoft Word。
- 另将三条陈述相邻排版。初稿的 Word 段落边框合并，改为仅在两框直接相邻时插入无框间隔，再渲染可见三个独立方框。
- 不含方框的 `assets/examples/reference.md` 经公开入口导出 PDF 与 TeX，报告复验通过。四页逐页检查正文、脚注、公式、表格、曲线与图注。TeX 正文未调用方框环境。最后一次修改相邻方框后，两份样张的八张页面图与此前已检查的页面一致。

## 兼容模板与回归

从文本模板抽出 XeLaTeX 示例，插入一条短定理及框外证明，编译两遍并查看一页渲染。行间积分与边框完整。兼容框只用于短陈述，不跨页。日志有字体尺寸替换及书签警告，无缺字或横向溢出。

本地 Recto 首轮 23 项中 22 项通过。隔离运行环境选用了与宏包版本不匹配的系统 XeLaTeX 格式。通过 `TEXFORMATS` 指向本机已有的用户格式后，模板 5 项均通过。相邻方框修正后复测模板及相关导出共 10 项，均通过。覆盖方框语法、无效输入、Word 公式和版式、代码与引文。

两个技能的 `check`、`package`、插件打包测试和 `git diff --check` 通过。独立包和插件中的 6 个 study-notes 文件与 46 个 Recto 文件均与正式源逐字节相同。未执行远端 CI、安装或发布。
