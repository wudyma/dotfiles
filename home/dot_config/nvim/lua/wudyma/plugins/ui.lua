local icons = Wudyma.icons
local pulse = require("wudyma.config.pulse")
local palette = require("wudyma.config.palette")
local tabs = require("wudyma.utils.tabline")
local lualine_utils = require("wudyma.utils.lualine")
local lazygit_utils = require("wudyma.utils.lazygit")

require("github-theme").setup({
	options = {
		transparent = true,
		darken = { floats = false },
	},
})

local pulse_group = vim.api.nvim_create_augroup("WudymaPulse", { clear = true })
vim.api.nvim_create_autocmd("ColorScheme", {
	group = pulse_group,
	pattern = "github_dark_default",
	callback = pulse.apply,
})
vim.api.nvim_create_autocmd({ "WinEnter", "WinLeave" }, {
	group = pulse_group,
	callback = function(event)
		if vim.g.colors_name == "github_dark_default" and pulse.in_preview() then
			pulse.focus_preview(event.event == "WinEnter")
		end
	end,
})
vim.cmd.colorscheme("github_dark_default")

require("mini.icons").setup()
require("mini.icons").mock_nvim_web_devicons()

-- Custom tabline setup
vim.o.showmode = false -- Lualine already displays the mode.
vim.o.showtabline = 1
vim.o.tabline = "%!v:lua.require('wudyma.utils.tabline').render()"

require("snacks").setup({
	styles = {
		float = { backdrop = false },
		notification = { wo = { winblend = 0 } },
	},
	bigfile = {
		enabled = true,
		size = 1536 * 1024,
		line_length = 1000,
		setup = function(ctx)
			vim.b[ctx.buf].completion = false
			vim.b[ctx.buf].snacks_indent = false
			vim.bo[ctx.buf].syntax = ""
			vim.opt_local.foldmethod = "manual"
			vim.opt_local.statuscolumn = ""
		end,
	},
	indent = { enabled = true },
	scroll = { enabled = false },
	picker = {
		enabled = true,
		prompt = "❯ ",
		sources = {
			files = { hidden = true },
			grep = { hidden = true },
		},
		layouts = {
			default = { layout = { width = 0.9, height = 0.9, min_width = 1, backdrop = false } },
			vertical = { layout = { width = 0.9, height = 0.9, min_width = 1, min_height = 1, backdrop = false } },
		},
	},
	notifier = { enabled = true, gap = 1 },
	statuscolumn = { enabled = true },
	words = { enabled = true },
	lazygit = {
		enabled = true,
		configure = true, -- auto-sets nvim-remote preset & syncs theme
		config = {
			-- Reuse the launch pane with Fish. Windows keeps Snacks' default editor.
			os = vim.fn.has("win32") == 0 and {
				edit = lazygit_utils.edit_command(),
				editAtLine = lazygit_utils.edit_command({ at_line = true }),
			} or nil,
		},
		theme = {
			[241] = { fg = "PulseMuted" },
			activeBorderColor = { fg = "PulseActiveBorder", bold = false },
			optionsTextColor = { fg = "Directory" },
			searchingActiveBorderColor = { fg = "PulseFocus", bold = true },
			unstagedChangesColor = { fg = "DiagnosticWarn" },
			cherryPickedCommitFgColor = { fg = "PulseCherryPick" },
			-- Override Snacks' default fg key so it emits a single color for the background.
			cherryPickedCommitBgColor = { fg = "PulseChip" },
		},
	},
})

require("tiny-cmdline").setup({
	title = { enabled = true },
	width = { min = 24 },
	position = {
		y = "20%",
	},
})

local layout = lualine_utils.layout()
local root_dir = lualine_utils.root_dir()
root_dir.fmt = layout.root

require("lualine").setup({
	options = {
		theme = pulse.statusline,
		section_separators = "",
		component_separators = "",
		globalstatus = true,
		disabled_filetypes = { statusline = { "dashboard", "alpha", "ministarter", "snacks_dashboard" } },
		refresh = {
			events = {
				"WinEnter",
				"BufEnter",
				"BufWritePost",
				"SessionLoadPost",
				"TabEnter",
				"TabClosed",
				"FileChangedShellPost",
				"VimResized",
				"Filetype",
				"CursorMoved",
				"CursorMovedI",
				"ModeChanged",
				-- Macro
				"RecordingEnter",
				"RecordingLeave",
			},
		},
	},
	sections = {
		lualine_a = {
			{ "mode", fmt = layout.mode },
		},
		lualine_b = {
			{
				"branch",
				icon = "",
				padding = 0,
				separator = { left = "", right = "" },
				cond = function()
					return vim.o.columns >= 72
				end,
				fmt = layout.branch,
			},
		},

		lualine_c = {
			root_dir,
			{
				lualine_utils.pretty_path({
					length = 3,
					width = layout.path_width,
					file_icon = true,
					relative = "cwd",
					modified_hl = "PulseModified",
					directory_hl = "PulseMuted",
					filename_hl = "PulsePath",
					modified_sign = " ●",
					readonly_icon = " 󰌾",
				}),
			},
		},
		lualine_x = {
			lualine_utils.macro_recording(),
			{
				"diagnostics",
				sources = { layout.diagnostics },
				diagnostics_color = {
					error = "DiagnosticError",
					warn = "DiagnosticWarn",
					info = "DiagnosticInfo",
					hint = "DiagnosticHint",
				},
				symbols = {
					error = icons.diagnostics.Error,
					warn = icons.diagnostics.Warn,
					info = icons.diagnostics.Info,
					hint = icons.diagnostics.Hint,
				},
			},
			{
				"diff",
				diff_color = { added = "GitSignsAdd", modified = "GitSignsChange", removed = "GitSignsDelete" },
				source = layout.diff,
				symbols = {
					added = icons.git.added,
					modified = icons.git.modified,
					removed = icons.git.removed,
				},
			},
		},
		lualine_y = {
			{ "progress", cond = layout.progress },
		},
		lualine_z = {
			{ "location", fmt = vim.trim },
		},
	},
})

require("incline").setup({
	window = {
		margin = { vertical = 0, horizontal = 1 },
		zindex = 10,
	},
	hide = {
		cursorline = "smart",
		focused_win = true,
		only_win = true,
	},
	render = function(props)
		local filename = vim.fn.fnamemodify(vim.api.nvim_buf_get_name(props.buf), ":t")
		if filename == "" then
			return
		end
		local icon, hl = MiniIcons.get("file", filename)
		filename = tabs.filename(filename, math.max(6, vim.api.nvim_win_get_width(props.win) - 8))
		return {
			{ icon, group = hl },
			{ " " .. filename, group = "PulseMuted" },
			{ vim.bo[props.buf].modified and " ●" or "", group = "PulseModified" },
		}
	end,
})

require("codediff").setup({
	highlights = {
		char_insert = palette.plus_word,
		char_delete = palette.minus_word,
	},
	explorer = {
		width = 32,
		auto_open_on_cursor = true,
		view_mode = "tree", -- "list" or "tree"
		line_stats = {
			enabled = true,
		},
	},
	diff = {
		compact = true,
		compact_context_lines = 8,
		compact_sync_folds = true, -- open/close folds in both panes together
	},
})

-- Adapt new review sessions to the current Rex pane, including after a resize.
local function review_layout()
	local narrow = vim.o.columns < 120
	local height = math.max(4, math.min(10, math.floor(vim.o.lines / 4)))
	require("codediff.config").setup({
		diff = { layout = narrow and "inline" or "side-by-side" },
		explorer = { position = narrow and "bottom" or "left", height = height },
		history = { height = height },
	})
end
review_layout()
vim.api.nvim_create_autocmd("VimResized", { callback = review_layout })

vim.diagnostic.config({
	float = { title = " Diagnostics ", title_pos = "center", header = "", source = "if_many" },
	underline = true,
	update_in_insert = false,
	virtual_text = {
		severity = vim.diagnostic.severity.ERROR,
		spacing = 2,
		source = "if_many",
		prefix = "•",
		format = function(diagnostic)
			return diagnostic.message:match("[^\n]+")
		end,
	},
	severity_sort = true,
	signs = {
		text = {
			[vim.diagnostic.severity.ERROR] = icons.diagnostics.Error,
			[vim.diagnostic.severity.WARN] = icons.diagnostics.Warn,
			[vim.diagnostic.severity.HINT] = icons.diagnostics.Hint,
			[vim.diagnostic.severity.INFO] = icons.diagnostics.Info,
		},
	},
})
