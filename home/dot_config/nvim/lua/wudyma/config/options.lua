-- Basic settings
vim.opt.number = true -- Line numbers
vim.opt.relativenumber = true -- Relative line numbers
vim.opt.title = true -- Use titlestring for window
vim.opt.cursorline = true -- Highlight current line
vim.opt.wrap = false -- Don't wrap lines
vim.opt.scrolloff = 10 -- Keep 10 lines above/below cursor
vim.opt.sidescrolloff = 8 -- Keep 8 columns left/right of cursor

-- Indentation
vim.opt.tabstop = 2 -- Tab width
vim.opt.shiftwidth = 2 -- Indent width
vim.opt.softtabstop = 2 -- Soft tab stop
vim.opt.expandtab = true -- Use spaces instead of tabs
vim.opt.smartindent = true -- Smart auto-indenting

-- Search settings
vim.opt.ignorecase = true -- Case insensitive search
vim.opt.smartcase = true -- Case sensitive if uppercase in search

-- Visual settings
vim.opt.termguicolors = true -- Enable 24-bit colors
vim.opt.signcolumn = "yes" -- Always show sign column
vim.opt.showmatch = true -- Highlight matching brackets
vim.opt.matchtime = 2 -- How long to show matching bracket
vim.opt.cmdheight = 0 -- Command line height
vim.opt.completeopt = "menuone,noinsert,noselect" -- Completion options
vim.opt.pumheight = 8 -- Popup menu height
vim.opt.pumblend = 0 -- Popup menu transparency
vim.opt.winborder = "rounded" -- The default border style of floating windows
vim.opt.laststatus = 3

-- File handling
vim.opt.writebackup = false -- Don't create backup before writing
vim.opt.swapfile = false -- Don't create swap files
vim.opt.undofile = true -- Persistent undo
vim.opt.undodir = vim.fn.expand("~/.cache/nvim/undodir") -- Undo directory
vim.opt.updatetime = 300 -- Faster completion
vim.opt.timeoutlen = 500 -- Key timeout duration
vim.opt.ttimeoutlen = 0 -- Key code timeout
vim.opt.exrc = true -- Load a trusted .nvim.lua from the current directory

-- Behavior settings
vim.opt.iskeyword:append("-") -- Treat dash as part of word
vim.opt.path:append("**") -- Include subdirectories in search
vim.opt.wildignore:append({ "*/node_modules/*" }) -- Ignore node_modules
vim.opt.mouse = "" -- Disable mouse support

-- Select the provider before unnamedplus initializes it. Rex hosts can
-- run without SSH variables. Keep native Windows and macOS local by default.
local ssh = vim.env.SSH_TTY or vim.env.SSH_CONNECTION
local rex = vim.env.TERM_PROGRAM == "rex" or (vim.env.REX_BLOCK or "") ~= ""
local remote_rex = rex and (vim.fn.has("linux") == 1 or vim.env.NVIM_REX_CLIPBOARD == "osc52")
if vim.g.clipboard == nil and (ssh or remote_rex) then
	vim.g.clipboard = "osc52"
end
vim.opt.clipboard:append("unnamedplus") -- Use system clipboard

-- Rex owns the shell cursor. Use Pulse mode cues inside Neovim's alternate screen.
if rex or vim.env.TERM == "xterm-rex" then
	vim.opt.guicursor = {
		"n-v-ve-sm:block-blinkon0",
		"i-c-ci:ver25-blinkwait700-blinkoff400-blinkon250",
		"r-cr:hor20-blinkon0",
		"o:hor50-blinkon0",
		"a:Cursor/lCursor",
	}
else
	vim.opt.guicursor =
		"n-v-c:block,i-ci-ve:ver25,r-cr:hor20,o:hor50,a:blinkwait700-blinkoff400-blinkon250-Cursor/lCursor,sm:block-blinkwait175-blinkoff150-blinkon175"
end

-- Folding settings
vim.opt.foldmethod = "expr" -- Use expression for folding
vim.opt.foldexpr = "v:lua.vim.treesitter.foldexpr()" -- Use treesitter for folding
vim.opt.foldlevel = 99 -- Start with all folds open

-- Split behavior
vim.opt.splitbelow = true -- Horizontal splits go below
vim.opt.splitright = true -- Vertical splits go right

-- Key mappings
vim.g.mapleader = " " -- Set leader key to space
vim.g.maplocalleader = " " -- Set local leader key (NEW)

-- Command-line completion
vim.opt.wildmode = "longest:full,full"
vim.opt.wildignore:append({ "*.o", "*.obj", "*.pyc", "*.class", "*.jar" })

-- Diff view
vim.opt.fillchars:append("diff:╱")

-- For floating cmdline and messages
local cmd_window
local msg_window = { height = 0.3 }
if vim.fn.has("nvim-0.13") == 1 then
	vim.opt.messagesopt:append({ maxheight = 50, timeout = 5000 })
else
	cmd_window = { height = 0.5 }
	msg_window.timeout = 5000
end
require("vim._core.ui2").enable({
	enable = true,
	msg = {
		targets = {
			[""] = "msg",
			empty = "cmd",
			bufwrite = "msg",
			confirm = "cmd",
			emsg = "pager",
			echo = "msg",
			echomsg = "msg",
			echoerr = "pager",
			completion = "cmd",
			list_cmd = "pager",
			lua_error = "pager",
			lua_print = "msg",
			progress = "pager",
			rpc_error = "pager",
			quickfix = "msg",
			search_cmd = "cmd",
			search_count = "cmd",
			shell_cmd = "pager",
			shell_err = "pager",
			shell_out = "pager",
			shell_ret = "msg",
			undo = "msg",
			verbose = "pager",
			wildlist = "cmd",
			wmsg = "msg",
			typed_cmd = "cmd",
		},
		cmd = cmd_window,
		dialog = { height = 0.5 },
		msg = msg_window,
		pager = { height = 0.5 },
	},
})
