require("mason").setup()
require("mason-tool-installer").setup({
	ensure_installed = {
		"tree-sitter-cli",
		"lua-language-server",
		"ruff",
		"ty",
		"prettier",
		"prettierd",
		{
			"selene",
			condition = function()
				local host = vim.uv.os_uname()
				-- Mason has no Linux ARM64 asset. The Unix installer supplies Selene via Homebrew.
				local linux_arm64 = host.sysname == "Linux" and (host.machine == "aarch64" or host.machine == "arm64")
				return not linux_arm64 and vim.fn.executable("selene") == 0
			end,
		},
		"shellcheck",
		"shfmt",
		"stylua",
		"eslint-lsp",
		"oxlint",
		"oxfmt",
		"tailwindcss-language-server",
		"vtsls",
		"copilot-language-server",
		"rust-analyzer",
	},
	auto_update = false,
	run_on_start = true,
})

local capabilities = {
	workspace = {
		fileOperations = {
			didRename = true,
			willRename = true,
		},
	},
}
vim.lsp.config("*", {
	capabilities = require("blink.cmp").get_lsp_capabilities(capabilities),
})

vim.lsp.enable({
	"eslint",
	"oxlint",
	"lua_ls",
	"ruff",
	"ty",
	"cssls",
	"vtsls",
	"tailwindcss",
	"glsl_analyzer",
	"rust_analyzer",
})
