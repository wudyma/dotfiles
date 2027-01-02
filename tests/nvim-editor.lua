vim.opt.runtimepath:prepend(vim.env.DOTFILES_NVIM)
local editor = require("wudyma.utils.editor")
vim.fn.writefile({ "{}" }, "package.json")
vim.cmd.edit("package.json")
local split = vim.api.nvim_get_current_win()
local buf = vim.api.nvim_get_current_buf()
local function original() end
vim.keymap.set("n", "q", original, { buffer = buf })

local function mapping(key)
	return vim.fn.maparg(key, "n", false, true).callback
end

local function check_split()
	assert(vim.api.nvim_get_current_win() == split)
	assert(mapping("q") == original)
	assert(mapping("<Esc>") == nil)
end

for _, key in ipairs({ "q", "<Esc>" }) do
	editor.open_package_json()
	local float = vim.api.nvim_get_current_win()
	assert(float ~= split and vim.api.nvim_get_current_buf() == buf)
	vim.api.nvim_buf_set_lines(buf, 0, -1, false, { '{"name":"example"}' })
	vim.api.nvim_set_current_win(split)
	check_split()
	vim.api.nvim_set_current_win(float)
	mapping(key)()
	assert(not vim.api.nvim_win_is_valid(float))
	check_split()
	assert(vim.bo.modified and vim.api.nvim_get_current_line() == '{"name":"example"}')
end

editor.open_package_json()
vim.cmd.close()
check_split()
