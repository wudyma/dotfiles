---@type vim.lsp.Config
return {
	on_attach = function(client)
		-- Let ty answer hover requests with Python type information.
		client.server_capabilities.hoverProvider = false
	end,
}
