---@type vim.lsp.Config
return {
	root_markers = { { "ruff.toml", ".ruff.toml", "pyproject.toml", "uv.lock", ".venv", ".git" } },
	on_attach = function(client)
		-- Let ty answer hover requests with Python type information.
		client.server_capabilities.hoverProvider = false
	end,
}
