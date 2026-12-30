---@type vim.lsp.Config
return {
	-- Equal priority keeps nested Python projects separate from the outer workspace.
	root_markers = {
		{ "ty.toml", "pyproject.toml", "uv.lock", ".venv", "setup.py", "setup.cfg", "requirements.txt", ".git" },
	},
}
