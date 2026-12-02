# CI/CD

发布取舍见 [标签决定发行版本](adr/0003-tag-driven-releases.md)，已完成的验证与待验层次见 [首轮验收](validation/2026-11-11-ci-cd.md)。执行入口为 [工作流](../../.github/workflows/ci.yml)、[本地检查](../../scripts/ci.py)和[打包／发布脚本](../../scripts/release.py)。

## 发布操作与完成条件

1. 确定本次版本和提交：新版本高于已有正式 Release，目标提交已合并到 `main`，且该提交的 CI 成功。
2. 按 [README 的标签命令](../../README.md#自动发布)推送一个标签，版本替换为本次目标。版本写入和发布交给 Actions，保持标签不变；等本次结束后再发下一个。
3. 按标签解析后的提交 SHA 核对并等待对应运行。`Full validation` 和 `Publish verified tag` 均成功、正式 Release 包含三个 ZIP 和 `SHA256SUMS`、`main` 的 `plugin.json` 已同步到该版本，才算发布完成。失败时进入下方对应的重跑分支。

验收 PR 或合并时，核对对应提交的 `Full validation`。全量检查必须成功，纯文档 PR 允许按下述路径规则跳过。两者的 `publish` 均应跳过。合并后的 `main` 检查单独确认，不用 PR 的结果代替。

## 日常检查

PR 仅修改根 `README.md` 或 `docs/` 下的 Markdown 时，只运行路径判断。`Full validation` 会返回 skipped，可作为 PR 必需检查。路径判断使用 PR 基点与 head 的完整 Git 差异。插件截图、skill 正文、样例、脚本以及混合改动都运行全量检查。每次 `main` 推送、标签和手动运行均执行全量验证。依赖版本与安装命令以 [环境配置](../../.github/actions/setup-recto/action.yml)为准。latexmk 单独安装并验证下载摘要，因为导出器依赖的 hook 接口在 4.84 才公开，不能直接使用 Ubuntu 的较旧版本。TeX Live 2023 和 pip 使用安装 action 自带的缓存。SVG/PDF 辅助工具使用 固定版本的 Ubuntu 软件包；其中 poppler-data 提供从中文 PDF 提取文字所需的字符映射。冷启动优先使用 Azure 镜像，超时或摘要校验失败时依次尝试 Ubuntu 主站和对应日期的快照。缓存命中也复核 SHA-256。更新这些包时同步快照日期和摘要。CI 使用仓库声明的依赖，不依赖开发者机器或私有 documents skill。

`scripts/ci.py` 默认在本地执行所有测试。CI 将 Recto 测试按每个测试类中方法名的顺序交错分配到两台 Ubuntu runner。一台同时运行发布测试。另一台校验两套样式的依赖、运行插件测试、构建三个 ZIP 并校验摘要。打包入口检查插件结构和每个 skill。随后在新的消费者目录解压插件，用包内样例与公开入口导出两套样式的 TeX、PDF、DOCX，并复验报告。使用随包字体；缺少 SVG 转换工具会失败，不能把对应测试跳过当成全通过。

成功安装包保存在 `release-bundle` artifact，并用与发布 job 相同的下载 action 取回，复验版本、ZIP 与校验文件，覆盖实际 artifact 传输。消费者 PDF、DOCX 与 JSON 报告保存在 `consumer-exports`，两类 artifact 保留 7 天。CI 检查正文转换及结构、编译和交付链路，不等于原生 Word／WPS 的视觉验收。相关排版变更仍按仓库约定进行人工逐页检查。

备齐依赖后，本地可运行：

```sh
python -m pip install -r requirements-dev.txt -r skills/recto/requirements.txt
python scripts/ci.py
# 演练指定版本；本地和 Actions 手动运行均不会自动发布。
python scripts/ci.py --tag v0.5.2
```

入口要求 Git 跟踪文件干净，产物和证据位于忽略目录 `output/recto/ci/` 与 `dist/`。

## 标签发布

仅推送 `vX.Y.Z` 正式标签触发发布；不支持预发布后缀或带前导零的版本。发布脚本校验标签仍指向本次验证的提交、提交已合并进 `main`、版本没有回退；相同版本仅用于重跑同一发布。所有发布任务串行，但 GitHub 可能替换尚未开始的待运行任务，因此需逐个发布。同一 PR 新推送会取消该 PR 的旧运行。`main` 推送和手动运行各自使用独立并发组。

标签会重新执行完整检查。发布 job 只下载同次工作流已验证的安装包，不另行打包。先创建草稿、上传三个 ZIP 和 `SHA256SUMS`，核对远端摘要与大小并下载逐字节比较，最后公开为最新正式 Release。说明由 GitHub 根据变更自动生成，全部检查失败都会阻止新的公开发布。

只有发布 job 获得 `contents: write`；其余 job 只读，PR 不获得发布权限。使用仓库自带 `GITHUB_TOKEN`，无需另配个人令牌。发布成功后通过 Contents API 仅更新 `main` 中 `plugin.json` 的版本，沿用 GitHub 令牌对应的提交身份，带当前文件 SHA 防止覆盖并发修改。使用该令牌产生的提交不会再触发 `push` 工作流，因此版本同步不会递归发布。参见 [GitHub 令牌事件规则](https://docs.github.com/en/actions/concepts/security/github_token)和 [Contents API](https://docs.github.com/en/rest/repos/contents#create-or-update-file-contents)。

现有 Marketplace 入口仍追踪 `main`。发布更新可被插件管理器发现，但不会替用户自动更新本机安装，也不会提交到 OpenAI 公共插件目录。

## 失败与重跑

- **验证失败**：修复代码后使用新标签；尚未公开的失败任务也可在输入未变时重跑。不要移动已推送的标签。
- **草稿上传或下载失败**：重跑会补齐草稿资产，核对后才公开。REST 发布列表可能暂时缺少已上传的草稿。脚本按标签向 GraphQL 取发行 ID，以该 ID 回读附件，再做同一套摘要和下载校验。只有草稿附件可以替换。
- **已公开但版本同步失败**：重跑发布 job，先核对原资产和下载结果，再补同步。不会再次上传正式资产；校验不一致则停止，避免把不同字节悄悄变成同一版本。
- **artifact 已过期**：重跑全部 jobs，重新验证和生成同版本包。若环境漂移使新包与正式资产不同，检查会停止；不能以覆盖正式资产解决。
- **main 增加了保护规则**：版本同步会遵守规则并明确失败，不绕过保护。需根据仓库的新维护流程调整同步方式。

发布标签不移动，源码清单不回写到标签提交。需要复现包时必须传入标签版本；GitHub 自动生成的源码归档不是带有新版清单的正式插件 ZIP。
