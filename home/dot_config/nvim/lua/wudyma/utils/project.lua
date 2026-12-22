local M = {}
local markers = { ".git", "lua", "package.json", "Makefile", "Cargo.toml", "go.mod", "pyproject.toml" }
local file = vim.fs.joinpath(vim.uv.os_homedir(), ".config/project-env/project.lua")
local resolver = vim.uv.fs_stat(file) and dofile(file)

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
	-- Called from lualine. Never start a runtime or rescan a workspace on redraw.
	local cached = vim.b.project_root
	if cached and cached.dir == dir then
		return cached.root
	end
	local root = resolver and resolver.root(dir) or vim.fs.root(dir, markers) or M.cwd()
	root = M.normalize(root)
	vim.b.project_root = { dir = dir, root = root }
	return root
end

function M.setup()
	if not resolver then
		return
	end
	-- A single editor can outlive the shell's cwd and serve unrelated projects.
	resolver.detach()
	for _, name in ipairs({ "ty", "ruff" }) do
		local markers_by_server = name == "ty" and { "ty.toml", "setup.py", "setup.cfg", "requirements.txt" }
			or { "ruff.toml", ".ruff.toml" }
		vim.list_extend(markers_by_server, { "pyproject.toml", "uv.lock", ".venv", ".git" })
		vim.lsp.config(name, {
			root_markers = { markers_by_server },
			cmd = function(dispatchers, config)
				local p = resolver.detect(config.root_dir or M.cwd(), "python")
				local exe = vim.fn.exepath(name)
				local env = {}
				if p and p.venv then
					env.VIRTUAL_ENV = p.venv
					-- Keep Mason's current ty even if the project pins an early alpha.
					if name == "ruff" and p.trusted then
						local local_ruff = vim.fs.joinpath(p.bins[1], vim.fn.has("win32") == 1 and "ruff.exe" or "ruff")
						if vim.fn.executable(local_ruff) == 1 then
							exe = local_ruff
						end
					end
				end
				config.project_exe = exe
				return vim.lsp.rpc.start({ exe, "server" }, dispatchers, { cwd = config.root_dir, env = env })
			end,
		})
	end
end

local function dependencies(p)
	if not p.venv then
		return "missing .venv or interpreter"
	end
	local site = vim.fs.joinpath(p.venv, "Lib/site-packages")
	if vim.fn.has("win32") == 0 then
		site = vim.fs.joinpath(p.venv, "lib/python" .. (p.version or "") .. "/site-packages")
	end
	if vim.fn.isdirectory(site) == 1 then
		for entry in vim.fs.dir(site) do
			if entry:match("%.dist%-info$") then
				return "installed packages found"
			end
		end
	end
	return "no installed packages found"
end

function M.info()
	local lines = {}
	local dir = directory()
	local p = resolver and (resolver.detect(dir, vim.bo.filetype) or resolver.detect(dir))
	if p then
		table.insert(lines, p.label .. (p.manager and p.manager ~= p.kind and " · " .. p.manager or ""))
		table.insert(lines, "Project: " .. p.root .. " (" .. p.marker .. ")")
		table.insert(lines, "Shell tools: " .. (p.trusted and "trusted" or "not trusted") .. " · " .. p.repo)
		if p.kind == "py" then
			table.insert(lines, "Python: " .. (p.python or "no project interpreter"))
			table.insert(lines, "Packages: " .. dependencies(p))
		elseif p.kind == "node" or p.kind == "bun" then
			table.insert(lines, "Workspace: " .. (p.workspace or p.root))
			table.insert(lines, "Modules: " .. (p.modules or "missing node_modules"))
			table.insert(lines, "TypeScript SDK: " .. (p.tsdk or "no local SDK"))
		end
	else
		table.insert(lines, "Root: " .. M.root())
	end
	local clients = vim.lsp.get_clients({ bufnr = 0 })
	if #clients == 0 then
		table.insert(lines, "No attached language servers")
	end
	for _, c in ipairs(clients) do
		table.insert(lines, c.name .. " @ " .. (c.root_dir or "single file"))
		if c.config.project_exe then
			table.insert(lines, "  " .. c.config.project_exe)
		end
	end
	vim.notify(table.concat(lines, "\n"))
end

return M
