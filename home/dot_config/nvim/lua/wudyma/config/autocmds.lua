-- Basic autocommands
local augroup = vim.api.nvim_create_augroup("UserConfig", {})

-- Older clients need a prompt to notice edits made in another terminal.
if vim.fn.has("nvim-0.13") == 0 then
	vim.api.nvim_create_autocmd({ "FocusGained", "TermClose" }, {
		group = augroup,
		command = "checktime",
	})
end

-- Highlight the current line on only the active buffer
local cursorline_group = vim.api.nvim_create_augroup("CursorLine", { clear = true })
vim.api.nvim_create_autocmd({ "VimEnter", "WinEnter", "BufWinEnter" }, {
	group = cursorline_group,
	pattern = "*",
	command = "setlocal cursorline",
})
vim.api.nvim_create_autocmd("WinLeave", {
	group = cursorline_group,
	pattern = "*",
	command = "setlocal nocursorline",
})

-- Highlight yanked text
vim.api.nvim_create_autocmd("TextYankPost", {
	group = augroup,
	callback = function()
		vim.hl.on_yank()
	end,
})

-- Custom filetypes
vim.filetype.add({
	extension = {
		mjml = "html",
	},
})
