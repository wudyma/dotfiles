---
name: remote-preview
description: 在远程主机上用 Rex 实时预览 PDF、图片、Markdown 和 HTML，或生成限时快照和原件下载链接。用户要求“预览一下”“给我一个链接”“下载原件”“在本地打开”，需要用 pls 列出可点击文件名，或在聊天中交付新生成、更新的可阅读成品时使用。适用于任意仓库。单纯分析文件、运行测试或请求公网发布时无需启动预览。
---

# 远程文件预览

先确定要看的成品。浏览器实时预览通过 Rex 转发，只读取远端指定文件。浏览器会接收数据，服务要求不缓存。原生打开会在客户端保存副本。不要把临时链接写入仓库或共享日志。

## 在 Codex 中交付

- 用户要看预览，或在聊天中交付 PDF、图片、Markdown、独立 HTML 等可预览成品时，为每个相关成品单独运行 `preview --json -- "report.pdf"`。把真实文件名作为可点击的 Markdown 链接文字，目标使用该文件实际返回的 `url`。放在回答开头，标注“实时预览”和 `expires` 的到期时间，明确时区。多份文件逐一核对路径、文件名和链接，不能用示例或其他文件的链接代替。服务失败时说明情况，保留项目要求的原件链接。普通讨论中提及的路径、源代码和临时文件不启用预览。
- 若用户要求直接在设备上打开浏览器预览，再执行 `rex open "$url"`。URL 只传给发起请求的设备。无法判定客户端时先给链接。
- 用户要下载时，用 `preview --json -- "report.pdf"` 返回的 `download_url` 给出“下载原件”链接，标明文件名、到期时间和时区。用户同时要预览和下载时，用同一次返回的 `url` 和 `download_url`。只要预览时，页面右上角已有“下载原件”。无需自动打开浏览器或传输副本。
- 只有用户明确要求原生打开或在本地应用中打开时，才用 `ropen "report.pdf"`。
- 实时模式会持续显示同一路径的新内容。需要固定版本、版本对比或即将复用该路径处理其他资料时，用 `preview --snapshot --json "report.pdf"`。旧版脚本仍可为原始文件生成独立静态快照，命令为 `uv run --no-project --no-cache python -I "$HOME/.agents/skills/remote-preview/scripts/preview.py" "report.pdf"`。
- 谨慎选择 HTML 和 Markdown 的本地资源。用 `preview --json site/index.html --asset css/main.css --asset 图/示意.png`，每个路径相对入口目录，逐项列出。仅预览可信 HTML。页面在沙箱内运行，外部资源、站点根路径或需要同源访问的脚本可能受限。不要自动暴露目录或执行陌生项目。已有 Slidev 服务可直接打开其 localhost 地址。
- 命令需要 Linux 用户级 systemd、用户总线和回环网络。受限沙箱中按工具规则申请主机执行权限。无全局命令时使用 `uv run --no-cache --no-project python -I "$HOME/.agents/skills/remote-preview/scripts/live.py" --json "report.pdf"`。

## 在 Rex 终端中使用

`pls` 列出当前目录，`pls 文件夹` 列出指定目录。按住 ⌘ 点击有下划线的文件名，或在 iPhone 和 iPad 上轻点。若客户端忽略 OSC 8 链接，用 `pls --links` 显示可点击的完整网址。管道和重定向默认仅输出文件名。原来的 `ls` 和原生文件路径点击行为保持不变。

每组列表由一个限时服务处理，只有点击的文件才会加载并监听。只链接该层目录下支持的普通文件，排除隐藏项、符号链接和带控制字符的文件名。相同目录、文件名集合和有效期参数会复用已有服务。新增文件后重跑 `pls`。用 `preview --stop .` 关闭当前目录的所有列表链接，或用 `preview --stop UNIT` 单独关闭某组列表。单文件服务独立管理。

```sh
preview --doctor
preview report.pdf
preview --page 3 report.pdf
preview --snapshot report.pdf
preview --link notes.md
preview --download report.pdf
preview --snapshot --download report.pdf
preview --list
preview --stop report.pdf
ropen report.pdf
```

默认打开浏览器。只打印预览链接用 `--link`，只打印下载链接用 `--download`。实时下载链接取最新完整版本，固定版本用 `--snapshot`。下载保留原文件名和原始内容，Markdown 和 HTML 只下载主文件，不打包依赖资源。下载和预览共用服务、访问范围和到期时间。

Mac 在 Rex 内按 ⌘ 点击，iPhone 或 iPad 轻点。普通 SSH 可在本地使用 `ssh -N -L 127.0.0.1:PORT:127.0.0.1:PORT HOST`，换入实际端口和 SSH 主机别名。明确区分主机验证与用户设备实测。

每个服务仅监听 IPv4 回环地址，使用随机路径。默认 120 分钟，`--minutes N` 范围为 1–1440。文件、资源和有效期参数均相同时复用实时服务，原到期时间不变。更改时长会生成新链接，旧链接仍按原时间到期。快照总是独立生成。按路径停止会关闭该文件的实时预览与快照，只关一个用 `preview --stop UNIT`。仅用户明确要求关闭所有此类预览时使用 `preview --stop-all`。不影响旧脚本的独立快照。

## 安装和检查

Linux 上由 chezmoi 同步本技能、命令入口和 PDF.js 静态资源。运行 `preview --doctor` 检查用户级 systemd、PDF.js、Pandoc 和查看器。命令需要 uv 和 Python 3.11 或以上。PDF.js 由 dotfiles 的 `.chezmoiexternal.toml` 固定版本并校验 SHA256，打开文件时无需访问外部 CDN。Markdown 公式由 Pandoc 和浏览器 MathML 展示。
