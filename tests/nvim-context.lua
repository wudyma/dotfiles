-- Run in a temporary working directory with the rendered configuration on runtimepath.
local context = require("wudyma.utils.context")
local copied
vim.fn.setreg = function(reg, text)
	assert(reg == "+")
	copied = text
end
vim.notify = function() end
vim.fn.mkdir("sample/.git", "p")
vim.fn.mkdir("sample/src", "p")
vim.cmd.edit("sample/src/hello.ts")
vim.bo.filetype = "typescript"
vim.api.nvim_buf_set_lines(0, 0, -1, false, { "hello", "world", "```" })
vim.api.nvim_win_set_cursor(0, { 2, 0 })
context.relative()
assert(copied == "src/hello.ts:2", copied)
context.absolute()
assert(copied == vim.fs.normalize(vim.fn.expand("%:p")) .. ":2", copied)
vim.cmd.normal({ "gg0lv2l", bang = true })
context.selection()
assert(copied == "src/hello.ts:1\n\n```ts\nell\n```", copied)
vim.cmd.normal({ "GVk", bang = true })
context.selection()
assert(copied == "src/hello.ts:2-3\n\n````ts\nworld\n```\n````", copied)
local ns = vim.api.nvim_create_namespace("review-test")
vim.diagnostic.set(ns, 0, {
	{ lnum = 1, col = 1, message = "second", severity = 2 },
	{ lnum = 0, col = 0, source = "test", code = 32, message = "first", severity = 1 },
})
context.diagnostics()
assert(copied == "src/hello.ts:1:1 ERROR [test 32] first\nsrc/hello.ts:2:2 WARN [LSP] second", copied)
vim.diagnostic.reset(ns, 0)
copied = nil
context.diagnostics()
assert(copied == nil)
package.loaded.gitsigns = {
	get_hunks = function()
		return { { head = "@@ -1 +0,0 @@", lines = { "-removed" }, added = { start = 0, count = 0 } } }
	end,
}
vim.cmd.normal({ "gg", bang = true })
context.hunk()
assert(copied == "src/hello.ts:1\n\n```diff\n@@ -1 +0,0 @@\n-removed\n```", copied)
copied = nil
vim.cmd.normal({ "G", bang = true })
context.hunk()
assert(copied == nil)
