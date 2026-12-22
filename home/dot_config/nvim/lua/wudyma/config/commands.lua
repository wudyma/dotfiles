vim.api.nvim_create_user_command("ToggleFormatter", function()
	require("wudyma.utils.editor").toggle_formatter()
end, { desc = "Toggle formatter for current buffer" })

vim.api.nvim_create_user_command("ProjectInfo", function()
	require("wudyma.utils.project").info()
end, { desc = "Show project environment and language servers for this file" })
