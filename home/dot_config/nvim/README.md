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
| 查看当前文件的项目环境 | `:ProjectInfo` |
| 检查语言服务 | 打开目标文件后运行 `:checkhealth vim.lsp` |
| 查看当前文件的格式化器 | `:ConformInfo` |
| 查询某个快捷键来自哪里 | 例如 `:verbose nmap ;f` |

默认加载 20 个插件，Blink 使用 1.x。新机器首次安装时，`vim.pack` 按 chezmoi 部署的 `nvim-pack-lock.json` 检出对应版本。

更新插件后，`cm tools --check` 会标记本机锁文件的变化。先用 `cm diff ~/.config/nvim/nvim-pack-lock.json` 检查差异。确认保留本机版本后，运行 `cm re-add ~/.config/nvim/nvim-pack-lock.json`，再用 `cmg` 审查并提交仓库中的锁文件。Windows 也使用这条路径。

从旧版本升级时，先执行 `cm apply` 并关闭 Neovim。在 dotfiles 仓库运行 `uv run install/cleanup-nvim.py` 预览，再加 `--apply` 将匹配原版本、没有本地源码修改的旧插件及对应服务端移到 `~/.local/state/dotfiles/nvim-retired-*/`。该目录也保留原锁文件。脚本只处理明确列出的项目，保留登录信息。Windows 下如果 Mason 使用了单独的启动脚本，按提示在 Neovim 中执行 `:MasonUninstall copilot-language-server`。

## 主题与编辑界面

默认配色名为 `github_dark_default`。[Pulse](lua/wudyma/config/pulse.lua) 在加载时套用 Starship 的调色板。编辑区透出终端底色，浮窗和当前行使用深石墨灰，选区使用深海蓝。终端自身的不透明度决定能否看到桌面。运行 `:echo g:colors_name` 可查看当前配色。[GitHub 主题项目](https://github.com/projekt0n/github-nvim-theme)

| 用途 | 做法 |
| --- | --- |
| 切回 Pulse | `:colorscheme github_dark_default` |
| 更改下次启动的主题 | 修改 [plugins/ui.lua](lua/wudyma/plugins/ui.lua) 中的 `vim.cmd.colorscheme(...)` |

普通浮窗、文件预览、补全和通知沿用 Rex 的背景与透明度。`winblend` 保持为 0，避免下层代码透出。圆角边框使用蓝灰色，当前操作区的边框更亮。浅蓝标题标明内容，深蓝底色标记选中行。

`sf` 和 `;f` 在 120 列及以上左右排列目录或列表与预览，较窄时把预览放在下方。打开 `sf` 时若不足 72 列，Oil 只显示图标和文件名。切回宽窗口后重新打开 `sf`，即可恢复权限、大小和修改时间。

Tree-sitter 提供基础高亮。语言服务返回语义标记后，Pulse 按符号在代码中的作用着色。类、接口和结构体用浅青色，函数和方法用蓝色，参数与装饰器用淡紫色，字段用浅蓝灰，模块和导入路径用冰青绿，只读变量和枚举成员用暖杏色。`self`、`cls`、`this` 等指代当前对象或类的名称用灰蓝斜体。

例如 `import jax.numpy as jnp` 中的模块名和别名都用冰青绿。对于 `from pkg import name` 这类导入，已识别的类和函数保留各自的颜色。缺少类型信息的小写导入名用中性灰蓝。未使用的导入会随诊断提示淡化。文档字符串用灰蓝斜体，普通字符串用薄荷绿，正则表达式用浅青色，转义符用暖杏色。

将光标移到符号上运行 `:Inspect`，可以查看 Tree-sitter 和语言服务分别给出了哪些标记。例如 ty 把 `self.config` 中的 `config` 标成普通变量时，Pulse 会保留 Tree-sitter 识别出的字段颜色。运行 `:ProjectInfo` 查看当前文件连接的语言服务。

状态栏用透明底的 `◇ NORMAL` 标识模式。普通模式用青色，插入模式用薄荷绿，可视模式用淡紫，替换模式用珊瑚红。Git 分支沿用 Starship 的深紫色圆角底，当前标签用深蓝色圆角底。其余标签和分屏文件名保持透明，暖黄色圆点表示未保存。

单标签时状态栏优先显示文件名和修改标记。长文件名从中间省略，尽量保留开头和扩展名。空间不足时先收起目录、进度和 Git 改动计数。小于 72 列时隐藏分支、改动计数和目录。小于 48 列时诊断只显示错误和警告，空间紧张时模式名缩成首字母。

多标签时文件名和修改圆点移到标签栏，状态栏保留目录和只读标记。同名文件会补上最短的区分路径，例如 `auth/index.ts` 和 `profile/index.ts`。关闭重名标签后自动恢复短文件名。标签栏优先保留当前文件，`‹` 和 `›` 表示还有其他标签。

Incline 仅标注分屏中的非活动窗口。Snacks 提供搜索和通知，行尾只显示错误的第一行，`;e` 列出所有诊断。插入模式下暂停刷新。颜色字面量通过背景色块预览。内置终端使用 Merino Dark 的 16 色。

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
| 复制选区、路径和行号范围 | 可视模式下按 `<leader>yc`，也保留 `<leader>cc` |
| 复制当前文件全部诊断、光标所在的未暂存差异块 | `<leader>yd`、`<leader>yh` |
| 编辑项目的 package.json（浮窗聚焦时按 `q` 或 `Esc` 关闭）、清理隐藏缓冲区 | `<leader>j`、`<leader>bd` |

`Ctrl-a` 全选，`+` 和 `-` 用于数字增减。`x` 使用黑洞寄存器，`<leader>p` 从寄存器 0 粘贴最近复制的内容。

### 与 Codex 和 Claude Code 协作

在 Rex 的另一个分屏中打开 CLI。用 `<leader>yf` 复制 `src/auth.ts:42`，或选中代码后用 `<leader>yc` 复制带 `src/auth.ts:42-48` 的 Markdown 代码块。复制操作只写入剪贴板，由你选择粘贴和发送的内容。诊断和差异也可能包含敏感信息。

外部工具写入文件时，Neovim 0.13 可自动刷新未修改的缓冲区。需要手动检查时运行 `:checktime`。先用 `<leader>dv` 查看全部改动，再用 `]c`、`[c` 和 `<leader>gh` 逐块审查并暂存。

### 在 Rex 和本地终端之间复制

在 SSH 会话或 Linux 上的 Rex 中，Neovim 通过 OSC 52 使用终端剪贴板。本地 Mac 继续使用系统剪贴板。启动前已指定的 `g:clipboard` 优先。

本地 Windows 的 Rex 和 Windows Terminal 默认使用 Windows 剪贴板。通过 Rex 连接远程 Windows 主机且没有 SSH 变量时，可在远端 PowerShell 的 `Profile.local.ps1` 中设置 `$env:NVIM_REX_CLIPBOARD = 'osc52'`。Windows Terminal 使用 `Ctrl+Shift+C/V` 复制粘贴，`Ctrl+V` 留给 Neovim 块选择。

- 远程复制到 Mac 时，按 `v` 选中文字后按 `y`，或用 `yy` 复制整行。在本地 Neovim 普通模式按 `"+p`，也可以进入插入模式按 `Cmd+V`。
- 从 Mac 粘贴到远程时，在远程 Neovim 插入模式按 `Cmd+V`。直接用 `p` 时，Rex 可能会询问是否允许读取剪贴板。
- 运行 `:echo provider#clipboard#Executable()` 可查看当前剪贴板提供程序。远程应显示 `OSC 52`。如果没有收到内容，检查终端和中间的多路复用器是否支持 OSC 52。

## 语言服务、补全与格式化

打开文件后用 `:ProjectInfo` 查看当前文件的项目目录、磁盘上的本地工具，以及已连接的语言服务和各自的工作区。这个命令只读取信息。切换文件不会修改 Neovim 进程的 `PATH` 或 `VIRTUAL_ENV`。

- Python 项目先在可信的仓库里运行 `uv sync`。ty 自动查找项目的 `.venv`。手动激活的环境可能优先，跨项目编辑时建议从干净的终端启动 Neovim。ty 和 Ruff 由 Mason 提供，分别读取项目配置。
- TypeScript 项目使用 `bun install` 准备依赖。vtsls 自动选择工作区的 TypeScript SDK，子包可以共享仓库根目录的版本。嵌套 Python 项目由 ty 和 Ruff 独立识别。
- 新语言沿用 nvim-lspconfig 的默认工作区规则。需要调整时，在 `after/lsp/<服务器名>.lua` 中覆盖该服务的配置。Starship 提示符的语言标记独立于编辑器。

| 文件或工具 | 当前行为 |
| --- | --- |
| Lua | `lua_ls` 识别 Neovim 运行时库，StyLua 格式化 |
| JavaScript / TypeScript | vtsls 提供类型和导航。按最近的配置文件选择 ESLint 或 Oxlint，同目录优先 Oxlint |
| CSS / SCSS / Less、Tailwind | 启用 cssls 和 Tailwind CSS 语言服务；cssls 忽略空规则警告 |
| Rust | rust-analyzer |
| Markdown、MDX | Marksman，MDX 复用 Markdown 解析器 |
| LaTeX、BibTeX | TexLab，`<leader>lp` 预览编译好的 PDF |
| Shell、Fish | Bash 使用 bashls，Conform 分别调用 shfmt 和 fish_indent |
| Python | Ruff 提供 lint 诊断、快速修复和格式化；ty 提供类型检查、补全、悬浮提示和定义跳转。Mason 安装两个服务器，打开 Python 文件时自动启用 |

Blink 提供 LSP、路径、片段和缓冲区补全。`Enter` 接受已选项，`Ctrl-y` 可直接选择并接受。使用 `<leader>i` 切换当前缓冲区的类型提示。

| 操作 | 快捷键 |
| --- | --- |
| 定义、声明、类型定义、引用 | `gd`、`gD`、 `gy`、`grr` |
| 源码定义或实现 | `gI`，vtsls 优先跳转源码定义 |
| 悬浮文档、签名帮助 | `K`、`gK`；插入模式用 `Ctrl-k` 看签名 |
| 代码操作、重命名、下一个诊断 | `<leader>ca`、`<leader>cr`、`Ctrl-j` |
| 查调用方、查看 LSP 配置 | `;c`、`<leader>cl` |
| 立即格式化、切换当前缓冲区的保存时格式化 | `<leader>f`、`:ToggleFormatter` |

保存时默认运行 Conform。JS/TS、JSON、CSS、HTML、Markdown、YAML 等文件按 oxfmt → prettierd → prettier 的顺序选择首个可用工具；oxfmt 要求项目中能找到对应配置。没有合适的外部格式化器时，配置允许回退到支持格式化的 LSP。

Tree-sitter 预装常用解析器，其他语言首次打开时按需安装。超过 1.5 MiB 或平均每行超过 1000 字节的文件使用 `bigfile` 文件类型，关闭自动格式化、语法解析、LSP、补全、颜色和 Git 行标记，改用手动折叠。

Selene 用于手动检查 Lua 代码。Unix 安装脚本通过 Homebrew 安装它；只链接了配置的 Linux ARM64 机器可运行 `brew install selene`。该平台使用 Homebrew 的原生二进制，Mason 跳过该工具。其他平台已有可执行文件时也会复用它。在 Neovim 中运行 `:echo exepath('selene')` 查看路径，编辑 Lua 文件时运行 `:!selene -- %:p:S` 检查已保存的内容。[Homebrew 安装包](https://formulae.brew.sh/formula/selene) · [Mason 平台清单](https://github.com/mason-org/mason-registry/blob/main/packages/selene/package.yaml)

## Git 操作

| 操作 | 快捷键 |
| --- | --- |
| 打开 Lazygit、浏览差异块 | `;g`、`;h` |
| 当前行归属、整个文件归属、打开归属提交中的文件 | `<leader>gb`、`<leader>gB`、`<leader>go` |
| 暂存当前差异块、暂存整个文件、确认后取消整个文件的暂存 | `<leader>gh`、`<leader>gs`、`<leader>gu` |
| 预览行内差异、上一处或下一处改动、确认后丢弃当前未暂存改动 | `<leader>gd`、`[c`、`]c`、`<leader>gr` |
| 打开 CodeDiff、当前文件历史、仓库历史 | `<leader>dv`、`<leader>dh`、`<leader>dH` |

新开 CodeDiff 视图时，少于 120 列使用行内对比和底部文件列表，较宽时使用左右对比。按 `t` 切换布局。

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
| [plugins/treesitter.lua](lua/wudyma/plugins/treesitter.lua)、[plugins/util.lua](lua/wudyma/plugins/util.lua) | 解析器清单与缩进；Oil 设置 |
| [utils](lua/wudyma/utils) | 标签栏、状态栏、Lazygit 返回原窗口、路径和缓冲区操作 |
