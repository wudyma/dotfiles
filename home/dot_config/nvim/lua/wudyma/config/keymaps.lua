local keymap = vim.keymap
local opts = { noremap = true, silent = true }

-- Do things without updating the registers
keymap.set("n", "x", '"_x')
keymap.set("n", "<Leader>p", '"0p')
keymap.set("n", "<Leader>P", '"0P')
keymap.set("v", "<Leader>p", '"0p')
keymap.set("n", "<Leader>c", '"_c')
keymap.set("n", "<Leader>C", '"_C')
keymap.set("v", "<Leader>c", '"_c')
keymap.set("v", "<Leader>C", '"_C')
keymap.set("n", "<Leader>d", '"_d')
keymap.set("n", "<Leader>D", '"_D')
keymap.set("v", "<Leader>d", '"_d')
keymap.set("v", "<Leader>D", '"_D')

-- Increment/decrement
keymap.set("n", "+", "<C-a>")
keymap.set("n", "-", "<C-x>")

-- Select all
keymap.set("n", "<C-a>", "gg<S-v>G")

-- Disable continuations
keymap.set("n", "<Leader>o", "o<Esc>^Da", opts)
keymap.set("n", "<Leader>O", "O<Esc>^Da", opts)

-- New tab
keymap.set("n", "te", ":tabedit<CR>")
keymap.set("n", "<tab>", ":tabnext<CR>", opts)
keymap.set("n", "<s-tab>", ":tabprev<CR>", opts)
-- Split window
keymap.set("n", "ss", ":split<Return>", opts)
keymap.set("n", "sv", ":vsplit<Return>", opts)
-- Move window
keymap.set("n", "sh", "<C-w>h")
keymap.set("n", "sk", "<C-w>k")
keymap.set("n", "sj", "<C-w>j")
keymap.set("n", "sl", "<C-w>l")

keymap.set("n", "<leader>i", function()
	local hints = vim.lsp.inlay_hint
	hints.enable(not hints.is_enabled({ bufnr = 0 }), { bufnr = 0 })
end, { desc = "Toggle inlay hints" })

local context = require("wudyma.utils.context")
keymap.set("n", "<leader>yf", context.relative, { desc = "Copy project path and line" })
keymap.set("n", "<leader>yp", context.absolute, { desc = "Copy absolute path and line" })
keymap.set("n", "<leader>yd", context.diagnostics, { desc = "Copy buffer diagnostics" })
keymap.set("n", "<leader>yh", context.hunk, { desc = "Copy current Git hunk" })
for _, key in ipairs({ "<leader>yc", "<leader>cc" }) do
	keymap.set("x", key, context.selection, { desc = "Copy selection with path and lines" })
end

keymap.set("n", "<leader>j", function()
	require("wudyma.utils.editor").open_package_json()
end, { desc = "Open package.json in floating window" })

keymap.set("n", "<leader>bd", function()
	require("wudyma.utils.editor").delete_hidden_buffers()
end, { desc = "Delete hidden buffers" })

require("wudyma.config.remote_preview")
