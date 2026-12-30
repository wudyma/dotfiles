-- File explorer
local oil = require("oil")
local tabs = require("wudyma.utils.tabline")
local detailed = {
	"icon",
	{ "permissions", highlight = "Comment" },
	{ "size", highlight = "PulseMuted" },
	{ "mtime", highlight = "Comment" },
}
local compact = { "icon" }
oil.setup({
	columns = detailed,
	keymaps = {
		["h"] = { "actions.parent", mode = "n" },
		["q"] = { "actions.close", mode = "n" },
	},
	view_options = {
		show_hidden = true,
	},
	float = {
		border = "rounded",
		max_height = 0.9,
		override = function(win)
			win.title, win.title_pos = " Files ", "center"
			return win
		end,
		get_win_title = function(win)
			local buf = vim.api.nvim_win_get_buf(win)
			local dir = oil.get_current_dir(buf)
			local title = dir and vim.fn.fnamemodify(dir, ":~") or vim.api.nvim_buf_get_name(buf)
			local width = vim.api.nvim_win_get_width(win)
			-- Oil asks for the title before splitting off the preview.
			local float = require("oil.config").float
			if float.preview_split == "right" then
				width = math.min(width, math.floor((float.max_width - float.padding) / 2))
			end
			return " " .. tabs.shorten(title, math.max(1, width - 4), true) .. " "
		end,
		win_options = {
			number = false,
			relativenumber = false,
			winblend = 0,
			winhighlight = "FloatBorder:PulseListBorder,CursorLine:PulseSelection",
		},
	},
	preview_win = {
		update_on_cursor_moved = true,
	},
	lsp_file_methods = {
		enabled = true,
		timeout_ms = 1000,
		autosave_changes = true,
	},
})

-- Oil replaces the scratch preview buffer on focus. Reapply only our two
-- highlights and keep the minimal window's other mappings intact.
vim.api.nvim_create_autocmd("BufWinEnter", {
	group = vim.api.nvim_create_augroup("WudymaOilPreview", { clear = true }),
	callback = function()
		if not vim.w.oil_preview then
			return
		end
		local win = vim.api.nvim_win_get_config(0)
		if win.relative == "" then
			return
		end
		local title = win.title and win.title[1] and win.title[1][1]
		if title and title ~= vim.w.pulse_preview_title then
			local name = tabs.filename(title, math.max(1, win.width - 4))
			vim.w.pulse_preview_title = " " .. name .. " "
			vim.api.nvim_win_set_config(0, { title = vim.w.pulse_preview_title, title_pos = "center" })
		end
		vim.opt_local.winhighlight:append({ FloatBorder = "PulsePreviewBorder", CursorLine = "PulseSelection" })
	end,
})

-- Rex can resize a session after startup. Measure when opening the browser.
local function open_float()
	local config = require("oil.config")
	local cols = vim.o.columns
	config.float.preview_split = cols < 120 and "below" or "right"
	config.float.max_width = math.min(200, math.max(1, math.floor(cols * 0.9) - 2))
	local columns = cols < 72 and compact or detailed
	if #config.columns ~= #columns then
		oil.set_columns(columns)
	end
	oil.open_float(nil, { preview = {} })
end

return { open_float = open_float }
