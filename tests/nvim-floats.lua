-- Render the Oil window settings offline, including a real scratch preview.
local config
package.loaded.oil = {
	setup = function(opts)
		config = opts
		config.float.padding = 2
		package.loaded["oil.config"] = config
	end,
	get_current_dir = function()
		return "/repos/very-long-directory-name/example/新版讲义/"
	end,
	set_columns = function(columns)
		config.columns = columns
	end,
	open_float = function(_, opts)
		assert(opts.preview)
	end,
}
local browser = require("wudyma.plugins.util")
for _, cols in ipairs({ 160, 80, 40, 71, 72, 119, 120 }) do
	vim.o.columns = cols
	browser.open_float()
	assert(config.float.preview_split == (cols < 120 and "below" or "right"))
	assert(#config.columns == (cols < 72 and 1 or 4))
	assert(config.float.max_width + 2 <= cols)
	assert(config.float.get_win_title(0):find("新版讲义/", 1, true))
end

local win = vim.api.nvim_open_win(vim.api.nvim_create_buf(false, true), true, {
	relative = "editor",
	style = "minimal",
	width = 32,
	height = 6,
	row = 1,
	col = 1,
	border = "rounded",
	title = "原始文件名称非常长的示例文件.test.ts",
})
vim.w.oil_preview = true
local function enter()
	vim.api.nvim_exec_autocmds("BufWinEnter", { buffer = 0 })
	local cfg = vim.api.nvim_win_get_config(win)
	assert(cfg.title_pos == "center")
	assert(vim.wo.winhighlight:find("FloatBorder:PulsePreviewBorder", 1, true))
	assert(vim.wo.winhighlight:find("EndOfBuffer:", 1, true))
	return cfg.title[1][1]
end
local title = enter()
assert(vim.fn.strwidth(title) <= 30 and title:match("…test%.ts $"))
assert(enter() == title)
vim.api.nvim_win_set_config(win, { title = "next.py" })
assert(enter() == " next.py ")
vim.api.nvim_win_close(win, true)
