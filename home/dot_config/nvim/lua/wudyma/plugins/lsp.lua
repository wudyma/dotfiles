require("wudyma.utils.project").setup()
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
		"css-lsp",
		"bash-language-server",
		"marksman",
		"texlab",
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

-- The nearest explicit linter config wins, including inside a monorepo.
-- Keep lspconfig's package.json and Vite detection when neither has a file.
local ox_configs = { ".oxlintrc.json", ".oxlintrc.jsonc", "oxlint.config.ts", "oxlint.config.mts" }
local configs = vim.list_extend(vim.deepcopy(ox_configs), {
	".eslintrc",
	".eslintrc.js",
	".eslintrc.cjs",
	".eslintrc.json",
	".eslintrc.yaml",
	".eslintrc.yml",
	"eslint.config.js",
	"eslint.config.mjs",
	"eslint.config.cjs",
	"eslint.config.ts",
	"eslint.config.mts",
	"eslint.config.cts",
})
local function linter_root(buf)
	local dir = vim.fs.dirname(vim.api.nvim_buf_get_name(buf))
	local marker = vim.fs.find(configs, { path = dir, upward = true, type = "file" })[1]
	if marker then
		return vim.fs.dirname(marker), vim.tbl_contains(ox_configs, vim.fs.basename(marker))
	end
end

local eslint_root = vim.lsp.config.eslint.root_dir
local oxlint_root = vim.lsp.config.oxlint.root_dir
vim.lsp.config("eslint", {
	root_dir = function(buf, on_dir)
		local _, use_ox = linter_root(buf)
		if not use_ox then
			eslint_root(buf, on_dir)
		end
	end,
})
vim.lsp.config("oxlint", {
	root_dir = function(buf, on_dir)
		local dir, use_ox = linter_root(buf)
		if use_ox then
			on_dir(dir)
		elseif not dir then
			oxlint_root(buf, function(root)
				if root then
					on_dir(root)
				end
			end)
		end
	end,
})
vim.lsp.config("marksman", { filetypes = { "markdown", "mdx", "markdown.mdx" } })

vim.lsp.enable({
	"eslint",
	"oxlint",
	"lua_ls",
	"ruff",
	"ty",
	"cssls",
	"vtsls",
	"tailwindcss",
	"bashls",
	"marksman",
	"texlab",
	"rust_analyzer",
})
