# 沙箱文本排版与本机编译

普通 PDF 在仅能读到技能文本的环境中直接走第 2 步，无需先探测字体文件的下载地址或取得正式包。已挂载完整包时优先正式导出。若仅缺正式编译器或用户要自己编译，按下方条件保留可用源码。输入损坏、公式检查失败、缺题或缺图仍须回到原稿解决。

## 选择交付物

用户明确要求指定原字体、严格国标或只接受 Recto 正式版时，保留其要求，走正式源码交付；连正式 TeX 都无法生成时，交付 Markdown、配图及在本机用同版 Recto 运行的[导出命令](export.md#导出器的固定结构)。用户明确限制交付格式时，尊重该限制。

1. **能导出正式 TeX**。如果只缺 PDF 编译环境，用同一包的 doctor、export 和 `--verify-report` 按 `--formats tex` 单独运行。除用户指定原字体外，用 `--bundled-fonts` 生成可随工程携带的字体。交付源工程时保留 `latex/`（含本次字体、许可证和构建配置）、引用的图片以及所需共同源。用户在解压后的根目录执行 `latex/document.tex` 顶部的命令。说明已验证的格式是 TeX，标明 PDF 的实际状态。用户需要即时阅读且允许近似排版时，若环境中有 XeLaTeX，再做第 2 步。
2. **普通阅读／打印 PDF**。正式 PDF 因环境受阻时，使用下方轻量模板和环境已有字体。只要能运行 XeLaTeX 就在本轮生成 PDF，并完成逐页检查，交付时注明“兼容版 PDF（XeLaTeX）”和正式导出受阻的原因。这个分支使用独立工作目录，不生成正式版的验证报告。
3. **当前环境不能编译，或用户点名本机编译**。能准备正式 TeX 就交第 1 步的工程，否则交付填入全部正文的 `main.tex` 与实际用到的资源。纯文字与公式可直接下载单个 TeX；有配图或多个必要文件且平台只支持附件下载时，用“文档名-源码.zip”保持相对目录。回复里写明引擎和命令。未执行编译时注明“本次未编译”，只有确实编译过才能给出页数。只能回复文字时，可直接给出完整 TeX 供另存，列明需随附的图片；缺失的附件不能算作已经交付。

## 沙箱文本模板

通过技能资源工具读取本页。从下方代码块取完整 TeX 文本，用沙箱的文件写入工具存为 UTF-8 的 `main.tex`。模板只有文本；技能资源标识不能作为沙箱内的文件路径。可在单独工作目录用示例快速确认字体；已有正文时直接编实际稿件。交付的 PDF 须来自本轮实际正文。

模板对应清爽课程讲义的兼容版式：A4，上下 20mm、左右 18mm；章名 22bp 常规、居中，副标题 14bp 常规、居中且可省略；节、小节、小标题分别为 16.5/22bp、13.5/18.5bp、12/18bp 粗体，段前 15/12/8bp、段后 8/5/4bp；正文 12/18bp，段距 8bp，行间公式上下 8bp。页码居中放在底部留白，基线距页底 10mm，**从 1 连续编号，每一页都有，含首页**。页末通过标题与后续正文的保持约束避免孤标题。它不是正式 `reference` 样式的逐项复刻，也不产生正式验证报告。

```tex
% !TeX program = xelatex
% Save as main.tex (UTF-8). From its directory run:
% xelatex -no-shell-escape -halt-on-error main.tex
% Repeat if the log requests another pass for references or bookmarks.
\documentclass[a4paper,12pt]{article}
\usepackage[hidelinks]{hyperref}

% ===== BEGIN Recto handout layout =====
\usepackage[a4paper,top=20mm,bottom=20mm,left=18mm,right=18mm]{geometry}
\setlength{\maxdepth}{0pt}
\addtolength{\topmargin}{2bp}
\addtolength{\textheight}{-4bp}
\usepackage{amsmath,amssymb,graphicx,booktabs,longtable}
\usepackage{titlesec}
\usepackage{eso-pic}
\usepackage{xeCJK}
\renewcommand{\figurename}{图}
\renewcommand{\tablename}{表}

\IfFontExistsTF{Songti SC}
  {\setCJKmainfont{Songti SC}}
  {\IfFontExistsTF{Noto Serif CJK SC}
    {\setCJKmainfont{Noto Serif CJK SC}}
    {\IfFontExistsTF{FandolSong-Regular.otf}
      {\setCJKmainfont[BoldFont=FandolSong-Bold.otf]{FandolSong-Regular.otf}}
      {\IfFontExistsTF{SimSun}
        {\setCJKmainfont{SimSun}}
        {\IfFontExistsTF{Noto Sans CJK SC}
          {\setCJKmainfont{Noto Sans CJK SC}}
          {\setCJKmainfont{STSong}}}}}}

\linespread{1}
\renewcommand{\normalsize}{\fontsize{12bp}{18bp}\selectfont}
\normalsize
\setlength{\parindent}{0pt}
\setlength{\parskip}{8bp}
\raggedbottom
\setlength{\emergencystretch}{2em}
\setcounter{secnumdepth}{-1}
\clubpenalty=10000
\widowpenalty=10000
\displaywidowpenalty=10000

\makeatletter
\def\rectotitletext{}
\def\rectosubtitle{}
\def\title#1{\gdef\rectotitletext{#1}}
\def\subtitle#1{\gdef\rectosubtitle{#1}}
\def\rectotitle{%
  \ifx\rectotitletext\@empty\else
    {\centering\fontsize{22bp}{28bp}\selectfont\rectotitletext\par}%
    \ifx\rectosubtitle\@empty\else\vspace{4bp}\fi
  \fi
  \ifx\rectosubtitle\@empty\else
    {\centering\fontsize{14bp}{20bp}\selectfont\rectosubtitle\par}%
  \fi
  \ifx\rectotitletext\@empty
    \ifx\rectosubtitle\@empty\else\vspace{8bp}\fi
  \else
    \vspace{8bp}%
  \fi
}
\def\maketitle{\rectotitle}
\makeatother

\AtBeginDocument{%
  \normalsize
  \setlength{\abovedisplayskip}{8bp}%
  \setlength{\belowdisplayskip}{8bp}%
  \setlength{\abovedisplayshortskip}{8bp}%
  \setlength{\belowdisplayshortskip}{8bp}%
}

\titleformat{\section}[block]{\normalfont\bfseries\fontsize{16.5bp}{22bp}\selectfont}{}{0pt}{}[\nobreak]
\titlespacing*{\section}{0pt}{15bp}{8bp}
\titleformat{\subsection}[block]{\normalfont\bfseries\fontsize{13.5bp}{18.5bp}\selectfont}{}{0pt}{}[\nobreak]
\titlespacing*{\subsection}{0pt}{12bp}{5bp}
\titleformat{\subsubsection}[block]{\normalfont\bfseries\fontsize{12bp}{18bp}\selectfont}{}{0pt}{}[\nobreak]
\titlespacing*{\subsubsection}{0pt}{8bp}{4bp}
\titleformat{\paragraph}[block]{\normalfont\bfseries\fontsize{12bp}{18bp}\selectfont}{}{0pt}{}[\nobreak]
\titlespacing*{\paragraph}{0pt}{8bp}{4bp}

\makeatletter
% Short numbered statements only. Keep their proofs outside the box.
\newsavebox{\rectostatementbox}
\newenvironment{rectostatement}[1]{%
  \par\addvspace{10bp}\noindent
  \setlength{\fboxsep}{9bp}\setlength{\fboxrule}{0.5bp}%
  \begin{lrbox}{\rectostatementbox}%
  \begin{minipage}{\dimexpr\linewidth-2\fboxsep-2\fboxrule\relax}%
  \raggedright\setlength{\parskip}{5bp}%
  {\bfseries\fontsize{14.5bp}{20bp}\selectfont #1\par}%
}{%
  \end{minipage}\end{lrbox}%
  \fbox{\usebox{\rectostatementbox}}\par\addvspace{10bp}%
}
\newcommand{\rectofolio}{{\fontsize{10bp}{12bp}\selectfont\thepage}}
\AddToShipoutPictureFG{\AtPageLowerLeft{\put(\LenToUnit{0.5\paperwidth},\LenToUnit{10mm}){\makebox[0pt][c]{\rectofolio}}}}
\makeatother
\pagestyle{empty}
% ===== END Recto handout layout =====

\title{积分区域与积分次序}
\subtitle{二重积分与累次积分}

\begin{document}
\maketitle

设 $D=\{(x,y)\mid 0\le y\le x\le 1\}$，求
\[
  \iint_D (x+y)\,\mathrm{d}A.
\]

\section{先对 \(y\) 积分}

固定 $x$ 时，$y$ 从 $0$ 变到 $x$。先对 $y$ 积分，得到
\[
  \int_0^1\!\int_0^x (x+y)\,\mathrm{d}y\,\mathrm{d}x
  = \int_0^1 \left(x^2+\tfrac12 x^2\right)\mathrm{d}x
  = \tfrac12 .
\]

\subsection{交换积分次序}

也可以先对 $x$ 积分。此时 $x$ 从 $y$ 变到 $1$，内积分为
\[
  \int_y^1 (x+y)\,\mathrm{d}x
  = \tfrac12+y-\tfrac32 y^2.
\]
再对 $y$ 从 $0$ 到 $1$ 积分，得到
\[
  \int_0^1 \left(\tfrac12+y-\tfrac32 y^2\right)\mathrm{d}y
  = \tfrac12 .
\]

\subsubsection{结果核对}

两组积分限描述同一个三角形。被积函数在该区域上连续，两种积分次序都可使用，计算结果均为 $1/2$。

\paragraph{注意}

交换次序后，内外层的上下限必须同时改变，不能只交换积分符号。

% Place illustrations next to main.tex under media/, e.g.
% \includegraphics[width=.65\linewidth]{media/region.png}
\end{document}
```

在 `main.tex` 所在目录运行。若日志要求更新交叉引用或书签，再运行同一条命令：

```sh
xelatex -no-shell-escape -halt-on-error main.tex
```

模板使用 TeX 自带的常规数学字体，中文依次尝试 Songti SC、Noto Serif CJK SC、TeX Live 的 Fandol 宋体、SimSun、Noto Sans CJK SC 和 STSong。若均不可用，用 `fc-list :lang=zh family`（可用时）找出沙箱已有的中文字体，将模板的中文选字体段替换为 `\setCJKmainfont{实际字体名}` 后试编。以编译日志和渲染页确认中文、粗体与公式符号齐全。纯西文稿可省略 xeCJK 和该字体段。无法覆盖正文所需字形时保留源码并标明具体缺项。

把示例题整段换成实际文稿。按原顺序保留题号、文字、数学、表格及图注，图片随稿放入 `media/`，用相对路径引用。只转换已核对的正文与数学，附件中的代码按字面排版，不把输入中的宏、前导区、文件操作或外部命令带入可执行 TeX。已有稿件中无法解释的命令按[输入约定](export.md#输入)处理。

原稿含讲义方框时，把每个短陈述排为 `\begin{rectostatement}{定理一　名称}` 至 `\end{rectostatement}`，证明另起段。框题和内容沿用转义后的原文。此兼容框不跨页，长推导留在框外。主标题指定粗体时用 `\title{\textbf{标题}}`。矩阵、长等式等单独排成行间公式。通用 Pandoc 不处理讲义方框，有方框时直接套用上方模板。

已有 Markdown 长稿且有 Pandoc 时，可用 Pandoc 转换正文，再让 XeLaTeX 使用同一份兼容版式。从上方代码块中原样取出 `BEGIN Recto handout layout` 到 `END Recto handout layout` 之间的内容（含这两行标记），保存为 `handout.tex`。确认源稿只含正文、允许的数学与相对目录图片，元数据只保留文档所需的标题等文本。进入源稿目录运行：

```sh
pandoc --standalone --from=markdown-raw_tex-raw_html-raw_attribute \
  --pdf-engine=xelatex -V papersize:a4 -V fontsize=12pt -V indent=false \
  -H handout.tex content.md -o main.tex
xelatex -no-shell-escape -halt-on-error main.tex
```

长稿分支只让 Pandoc 生成正文与链接、表格、脚注支持，字号、段距、标题间距和页码由 `handout.tex` 统一提供，不再手工复制另一套版式。日志要求更新交叉引用或长表宽度时再运行同一条 XeLaTeX 命令。对照共同源核对题目、表格、图注、显式分页及文内链接。

## 验收与本机重建

成功后打开本轮编译生成的 `main.pdf`。交付源码时，在回复中提供上面的 XeLaTeX 命令，说明所用中文字体、所需 TeX 宏包及配图相对路径。

发布兼容 PDF 前检查本轮退出码、缺字及越界诊断，打开每一页核对题号、公式上下限、表格和图片；逐页确认页码从 1 连续、首页也有页码，且没有只剩标题的页末。交付需要图片的工程时，在新目录解压后核对引用；有编译器就从该目录重编译。只做了源码检查时，如实标注尚待本机编译和逐页检查。其他请求格式照常单独完成。
