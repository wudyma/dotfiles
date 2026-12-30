local M = {}

-- Only for relative paths in the UI. Each language server defines its own root.
local markers = {
	{
		".git",
		"Makefile",
		"lua",
		"package.json",
		"bun.lock",
		"deno.json",
		"Cargo.toml",
		"go.mod",
		"go.work",
		"pyproject.toml",
		"uv.lock",
		".venv",
	},
}

function M.normalize(path)
	return vim.fs.normalize(vim.uv.fs_realpath(path) or path)
end

function M.cwd()
	return M.normalize(vim.fn.getcwd())
end

local function directory()
	local name = vim.api.nvim_buf_get_name(0)
	return name == "" and M.cwd() or vim.fs.dirname(name)
end

function M.root()
	local dir = directory()
	-- Called from lualine. Never rescan a workspace on redraw.
	local cached = vim.b.project_root
	if cached and cached.dir == dir then
		return cached.root
	end
	local root = M.normalize(vim.fs.root(dir, markers) or M.cwd())
	vim.b.project_root = { dir = dir, root = root }
	return root
end

-- Report files on disk without selecting an interpreter or starting a server.
local function local_file(relative)
	local dir = directory()
	local repo = vim.fs.root(dir, ".git")
	return vim.fs.find(relative, {
		path = dir,
		upward = true,
		stop = vim.fs.dirname(repo or M.root()),
		type = "file",
		follow = true,
	})[1] or "not found"
end

function M.info()
	local lines = { "Root: " .. M.root() }
	local ft = vim.bo.filetype
	if ft == "python" then
		local python = vim.fn.has("win32") == 1 and "Scripts/python.exe" or "bin/python"
		table.insert(lines, "Local .venv: " .. local_file(".venv/" .. python))
		if vim.env.VIRTUAL_ENV then
			table.insert(lines, "VIRTUAL_ENV: " .. vim.env.VIRTUAL_ENV)
		end
	elseif ft:match("^typescript") or ft:match("^javascript") then
		table.insert(lines, "Local TypeScript SDK: " .. local_file("node_modules/typescript/lib/tsserver.js"))
	end

	local clients = vim.lsp.get_clients({ bufnr = 0 })
	if #clients == 0 then
		table.insert(lines, "No attached language servers")
	end
	for _, client in ipairs(clients) do
		table.insert(lines, client.name .. " @ " .. (client.root_dir or "single file"))
	end
	vim.notify(table.concat(lines, "\n"))
end

return M
