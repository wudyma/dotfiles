# wudyma 的 Neovim 配置

从项目根目录运行 `nvim .` 浏览目录，或用 `nvim 文件名` 直接编辑。默认主题是以透明 GitHub Dark Default 为底的 **Pulse**。下文的 `<leader>` 和 `<localleader>` 都是空格。例如，`<leader>yf` 表示在普通模式下依次按空格、`y`、`f`。

## 启动与插件管理

这套配置使用 Neovim 0.12+ 的内置插件管理器 `vim.pack`。chezmoi 将本目录部署到 `~/.config/nvim`，Windows 下还会将此目录链接到 `%LOCALAPPDATA%\nvim`。可在编辑器中运行 `:echo stdpath('config')` 确认当前入口。

首次启动时，Neovim 通过 Git 安装插件，Mason 安装声明的外部工具，Tree-sitter 下载并编译解析器。首次安装需要网络、Git 和 C 编译器。文件与内容搜索分别使用 `fd` 和 `rg`，Git 界面需要 `lazygit`。Nerd Font 可显示文件图标和标签栏分隔符。

| 操作 | 命令 |
| --- | --- |
| 查看已登记插件及版本 | `:lua vim.print(vim.pack.get())` |
| 查看并更新插件 | `:lua vim.pack.update()`，检查差异后在确认缓冲区执行 `:write` |
| 查看外部工具和安装错误 | `:Mason`、`:MasonLog` |
| 检查语言服务 | 打开目标文件后运行 `:checkhealth vim.lsp` |
| 查看当前文件的格式化器 | `:ConformInfo` |
| 查询某个快捷键来自哪里 | 例如 `:verbose nmap ;f` |

插件提交记录在本机配置目录的 `nvim-pack-lock.json`，Git 忽略这个文件。新机器首次安装时会重新解析插件版本。其中 Blink 使用 1.x，MiniDiff 使用上游的 `feat/grouping` 分支。

## 主题与编辑界面

默认配色名为 `github_dark_default`。[Pulse](lua/wudyma/config/pulse.lua) 在加载时套用 Starship 的调色板。编辑区透出终端底色，浮窗和当前行使用深石墨灰，选区使用深海蓝。终端自身的不透明度决定能否看到桌面。运行 `:echo g:colors_name` 可查看当前配色。[GitHub 主题项目](https://github.com/projekt0n/github-nvim-theme)

| 用途 | 做法 |
| --- | --- |
| 当前会话切换到透明的 Solarized Osaka | `:colorscheme solarized-osaka` |
| 切回 Pulse | `:colorscheme github_dark_default` |
| 更改下次启动的主题 | 修改 [plugins/ui.lua](lua/wudyma/plugins/ui.lua) 中的 `vim.cmd.colorscheme(...)` |

状态栏用透明底的 `◇ NORMAL` 标识模式。普通模式用青色，插入模式用薄荷绿，可视模式用淡紫，替换模式用珊瑚红。Git 分支沿用 Starship 的深紫色圆角底，当前标签用深蓝色圆角底。其余标签和分屏文件名保持透明，暖黄色圆点表示未保存。

单标签时状态栏优先显示文件名和修改标记。长文件名从中间省略，尽量保留开头和扩展名。空间不足时先收起目录、进度和 Git 改动计数。小于 72 列时隐藏分支、改动计数和目录。小于 48 列时诊断只显示错误和警告，空间紧张时模式名缩成首字母。

多标签时文件名和修改圆点移到标签栏，状态栏保留目录和只读标记。同名文件会补上最短的区分路径，例如 `auth/index.ts` 和 `profile/index.ts`。关闭重名标签后自动恢复短文件名。标签栏优先保留当前文件，`‹` 和 `›` 表示还有其他标签。

Incline 仅标注分屏中的非活动窗口。Snacks 提供搜索和通知，诊断按严重程度排序，插入模式下暂停刷新。颜色字面量通过背景色块预览。内置终端使用 Merino Dark 的 16 色。

## 日常编辑

默认使用相对行号、两空格缩进和智能大小写搜索。长行保持单行显示，新分屏向下或向右打开。折叠使用 Tree-sitter，文件初始展开。配置启用了持久撤销和系统剪贴板，剪贴板功能需要终端环境支持。

| 任务 | 普通模式按键 |
| --- | --- |
| 找文件、搜项目文本、恢复上次搜索 | `;f`、`;r`、`;;`，文件搜索和文本搜索均包含隐藏文件 |
| 查看缓冲区、诊断、通知 | 连按两次反斜杠、`;e`、`;n` |
| 浏览当前目录 | `sf` 打开 Oil 浮窗，`h` 返回上级，`q` 关闭 |
| 水平或垂直分屏 | `ss`、`sv`；用 `sh`、`sj`、`sk`、`sl` 移到左、下、上、右窗口 |
| 新建、下一个、上一个标签页 | `te`、`Tab`、`Shift-Tab` |
| 复制带行号的相对路径、绝对路径 | `<leader>yf`、`<leader>yp` |
| 复制选区为 Markdown 代码块 | 可视模式下按 `<leader>cc` |
| 查看项目的 package.json、清理隐藏缓冲区 | `<leader>j`、`<leader>bd` |

有几处编辑键改变了 Vim 的默认行为。`dw` 向后删除一个词，`Ctrl-a` 全选，`+` 和 `-` 用于数字增减。`x` 使用黑洞寄存器，`<leader>p` 从寄存器 0 粘贴最近复制的内容。

### 在 Rex 和本地终端之间复制

在 SSH 会话或 Linux 上的 Rex 中，Neovim 通过 OSC 52 使用终端剪贴板。本地 Mac 继续使用系统剪贴板。启动前已指定的 `g:clipboard` 优先。

本地 Windows 的 Rex 和 Windows Terminal 默认使用 Windows 剪贴板。通过 Rex 连接远程 Windows 主机且没有 SSH 变量时，可在远端 PowerShell 的 `Profile.local.ps1` 中设置 `$env:NVIM_REX_CLIPBOARD = 'osc52'`。Windows Terminal 使用 `Ctrl+Shift+C/V` 复制粘贴，`Ctrl+V` 留给 Neovim 块选择。

- 远程复制到 Mac 时，按 `v` 选中文字后按 `y`，或用 `yy` 复制整行。在本地 Neovim 普通模式按 `"+p`，也可以进入插入模式按 `Cmd+V`。
- 从 Mac 粘贴到远程时，在远程 Neovim 插入模式按 `Cmd+V`。直接用 `p` 时，Rex 可能会询问是否允许读取剪贴板。
- 运行 `:echo provider#clipboard#Executable()` 可查看当前剪贴板提供程序。远程应显示 `OSC 52`。如果没有收到内容，检查终端和中间的多路复用器是否支持 OSC 52。

## 语言服务、补全与格式化

| 文件或工具 | 当前行为 |
| --- | --- |
| Lua | `lua_ls` 识别 Neovim 运行时库，StyLua 格式化 |
| JavaScript / TypeScript | 启用 vtsls、ESLint 和 Oxlint，实际附加取决于文件类型、项目配置和工具可用性 |
| CSS / SCSS / Less、Tailwind | 启用 cssls 和 Tailwind CSS 语言服务；cssls 忽略空规则警告 |
| Rust、GLSL | 分别启用 rust-analyzer、glsl_analyzer |
| Shell、Fish | Conform 分别调用 shfmt 和 fish_indent |
| Python | Ruff 提供 lint 诊断、快速修复和格式化；ty 提供类型检查、补全、悬浮提示和定义跳转。Mason 安装两个服务器，打开 Python 文件时自动启用 |

Blink 提供补全菜单、LSP 补全和内置片段支持，使用 Enter 预设。Copilot 单独显示行内建议；先通过 `:Copilot auth` 授权，再用 `Ctrl-l` 接受整条、`Alt-l` 接受一个词、`Ctrl-]` 忽略建议。

| 操作 | 快捷键 |
| --- | --- |
| 定义、声明、类型定义、引用 | `gd`、`gD`、`gy`、`gr` |
| 源码定义或实现 | `gI`，vtsls 优先跳转源码定义 |
| 悬浮文档、签名帮助 | `K`、`gK`；插入模式用 `Ctrl-k` 看签名 |
| 代码操作、重命名、下一个诊断 | `<leader>ca`、`<leader>cr`、`Ctrl-j` |
| 查调用方、查看 LSP 配置 | `;c`、`<leader>cl` |
| 立即格式化、切换当前缓冲区的保存时格式化 | `<leader>f`、`:ToggleFormatter` |

保存时默认运行 Conform。JS/TS、JSON、CSS、HTML、Markdown、YAML 等文件按 oxfmt → prettierd → prettier 的顺序选择首个可用工具；oxfmt 要求项目中能找到对应配置。没有合适的外部格式化器时，配置允许回退到支持格式化的 LSP。

Tree-sitter 负责解析、折叠和适用文件的缩进。配置请求安装 Lua、Python、Rust、Go、JS/TS、Markdown、YAML 等解析器，MDX 复用 Markdown 解析器。Mason 的工具包和 Tree-sitter 的解析器分别管理，安装了解析器的语言仍可能需要单独的语言服务器。

### 本机验证记录（2026-12-07）

在 Linux ARM64、Neovim 0.12.7 上验证了 24 个插件的加载及锁定版本。临时 Lua 项目中，lua_ls 成功附加，Tree-sitter 能解析文件，保存时 StyLua 正常格式化；Oil 能打开目录，Snacks 能搜到样例文件。Pulse 保留活动和非活动编辑窗口的透明背景，普通浮窗使用深色面板。

Selene 用于手动检查 Lua 代码。Unix 安装脚本通过 Homebrew 安装它；只链接了配置的 Linux ARM64 机器可运行 `brew install selene`。该平台使用 Homebrew 的原生二进制，Mason 跳过该工具。其他平台已有可执行文件时也会复用它。在 Neovim 中运行 `:echo exepath('selene')` 查看路径，编辑 Lua 文件时运行 `:!selene -- %:p:S` 检查已保存的内容。[Homebrew 安装包](https://formulae.brew.sh/formula/selene) · [Mason 平台清单](https://github.com/mason-org/mason-registry/blob/main/packages/selene/package.yaml)

本机编辑器的 PATH 中仍缺少 `vscode-css-language-server` 和 `glsl_analyzer`；如需相应功能，CSS 项目可提供本地服务器，GLSL 服务器需在 PATH 中可用。

## Git 操作

| 操作 | 快捷键 |
| --- | --- |
| 打开 Lazygit、浏览差异块 | `;g`、`;h` |
| 当前行归属、整个文件归属、打开归属提交中的文件 | `<leader>gb`、`<leader>gB`、`<leader>go` |
| 暂存当前差异块、切换整个缓冲区的暂存状态 | `<leader>gh`、`<leader>gs` |
| 切换行内差异覆盖层、跳到后一处或前一处改动 | `<leader>gd`、`]c`、`[c` |
| 打开 CodeDiff、当前文件历史、仓库历史 | `<leader>dv`、`<leader>dh`、`<leader>dH` |

## 修改配置时从哪里入手

| 文件 | 职责 |
| --- | --- |
| [init.lua](init.lua) | 初始化全局工具表 Wudyma，依次加载选项、映射、自动命令和插件 |
| [config](lua/wudyma/config) | 基础编辑选项、窗口操作、自动命令、ToggleFormatter 和兼容性处理 |
| [plugins/init.lua](lua/wudyma/plugins/init.lua) | 插件来源、版本约束和加载顺序。仅本机需要的插件可写在同目录的 local.lua，Git 会忽略它 |
| [plugins/ui.lua](lua/wudyma/plugins/ui.lua) | 主题、状态栏、Snacks、诊断显示和差异界面 |
| [plugins/keymaps.lua](lua/wudyma/plugins/keymaps.lua) | 搜索、LSP、Git 和文件浏览快捷键 |
| [plugins/editor.lua](lua/wudyma/plugins/editor.lua) | Blink、自动配对、Conform 和颜色预览 |
| [plugins/lsp.lua](lua/wudyma/plugins/lsp.lua)、[after/lsp](after/lsp) | Mason 工具清单、启用的服务器，以及按服务器划分的覆盖配置 |
| [plugins/treesitter.lua](lua/wudyma/plugins/treesitter.lua)、[plugins/util.lua](lua/wudyma/plugins/util.lua) | 解析器清单与缩进；Oil 和 Copilot 设置 |
| [utils](lua/wudyma/utils) | 标签栏、状态栏、Lazygit 返回原窗口、路径和缓冲区操作 |
