-- Loaded by Neovim and by the interactive shells via nvim -l.
local M = {}
local fs, uv = vim.fs, vim.uv
local windows = vim.fn.has("win32") == 1
local sep = windows and ";" or ":"
local state = fs.joinpath(uv.os_homedir(), ".local/state/project-env")

-- The nearest directory wins. Order breaks ties for the shell. Editors can
-- request a filetype, e.g. a Python buffer in a Bun workspace.
local rules = {
	{
		"py",
		{ "pyproject.toml", "uv.lock", "ty.toml", "setup.py", "requirements.txt", ".venv", ".python-version" },
		ft = { "python" },
	},
	{
		"deno",
		{ "deno.json", "deno.jsonc", "deno.lock" },
		ft = { "javascript", "typescript", "typescriptreact", "javascriptreact" },
	},
	{
		"node",
		{
			"bun.lock",
			"bun.lockb",
			"pnpm-lock.yaml",
			"yarn.lock",
			"package-lock.json",
			"package.json",
			".node-version",
			".nvmrc",
		},
		ft = { "javascript", "typescript", "typescriptreact", "javascriptreact", "vue", "svelte" },
	},
	{
		"rust",
		{ "Cargo.toml", "rust-toolchain.toml", "rust-toolchain" },
		version = { "rust-toolchain.toml", 'channel%s*=%s*"([%w.-]+)"' },
	},
	{ "go", { "go.work", "go.mod" }, version = { "go.mod", "\ngo%s+([%d.]+)" } },
	{ "zig", { "build.zig" } },
	{
		"jvm",
		{ "pom.xml", "build.gradle", "build.gradle.kts", "settings.gradle.kts" },
		ft = { "java", "kotlin", "groovy" },
		version = { ".java-version" },
	},
	{ "dotnet", { "global.json", "*.sln", "*.slnx", "*.csproj", "*.fsproj" }, ft = { "cs", "fsharp" } },
	{ "ruby", { "Gemfile", ".ruby-version" }, bin = "bin", version = { ".ruby-version" } },
	{ "php", { "composer.json" }, bin = "vendor/bin" },
	{ "swift", { "Package.swift" } },
	{ "elixir", { "mix.exs" } },
	{ "dart", { "pubspec.yaml" } },
	{ "julia", { "Project.toml" } },
	{ "lua", { ".luarc.json", "*.rockspec" } },
	{ "c++", { "CMakeLists.txt", "meson.build", "compile_commands.json" }, ft = { "c", "cpp", "objc", "objcpp" } },
}

local function read(path)
	local stat = uv.fs_stat(path)
	if not stat or stat.type ~= "file" then
		return ""
	end
	local fd = uv.fs_open(path, "r", 0)
	if not fd then
		return ""
	end
	local data = uv.fs_read(fd, 16384, 0)
	uv.fs_close(fd)
	return data or ""
end

local function exists(path)
	return uv.fs_stat(path) ~= nil
end

local function match(dir, ft)
	-- One listing per directory, independent of the number of languages.
	local entries = {}
	for entry, kind in fs.dir(dir, { plain = true }) do
		entries[entry] = entry
		if kind == "file" then
			local suffix = entry:match("%.[^.]+$")
			if suffix then
				entries["*" .. suffix] = entry
			end
		end
	end
	for _, rule in ipairs(rules) do
		if not ft or vim.tbl_contains(rule.ft or { rule[1] }, ft) then
			for _, name in ipairs(rule[2]) do
				if entries[name] then
					return rule, entries[name]
				end
			end
		end
	end
end

local function trust_file(root)
	return fs.joinpath(state, vim.fn.sha256(root))
end

function M.trust(root, enable)
	local file = trust_file(root)
	if enable then
		vim.fn.mkdir(state, "p", 448)
		if vim.fn.writefile({ root }, file, "b") ~= 0 or read(file) ~= root then
			error("Could not save trust for " .. root)
		end
	else
		local ok, err, code = uv.fs_unlink(file)
		if not ok and code ~= "ENOENT" then
			error("Could not revoke trust for " .. root .. ": " .. err)
		end
	end
end

local function runtime(name)
	-- Ignore relative PATH entries and Windows' implicit current-directory lookup.
	local exe
	for _, dir in ipairs(vim.split(vim.env.PATH or "", sep, { plain = true })) do
		if dir:match("^/") or dir:match("^%a:[/\\]") then
			local candidate = fs.joinpath(dir, windows and name .. ".exe" or name)
			if vim.fn.executable(candidate) == 1 then
				exe = candidate
				break
			end
		end
	end
	if not exe then
		return
	end
	local ok, result = pcall(function()
		return vim.system(
			{ exe, "--version" },
			{ cwd = uv.os_homedir(), text = true, env = { NODE_OPTIONS = "", BUN_OPTIONS = "" } }
		):wait(300)
	end)
	if ok and result.code == 0 then
		return result.stdout:match("v?(%d+%.%d+%.%d+)")
	end
end

local function python(p, dirs)
	for _, dir in ipairs(dirs) do
		local env = fs.joinpath(dir, ".venv")
		local bin = fs.joinpath(env, windows and "Scripts" or "bin")
		local exe = fs.joinpath(bin, windows and "python.exe" or "python")
		if exists(fs.joinpath(dir, "uv.lock")) then
			p.manager = "uv"
		end
		if exists(env) then
			local cfg = read(fs.joinpath(env, "pyvenv.cfg"))
			if cfg ~= "" and vim.fn.executable(exe) == 1 then
				p.venv, p.python, p.bins[1] = env, exe, bin
				p.version = cfg:match("version_info%s*=%s*(%d+%.%d+)") or cfg:match("version%s*=%s*(%d+%.%d+)")
				if cfg:find("uv = ", 1, true) then
					p.manager = "uv"
				end
			end
			break
		end
		if p.manager or exists(fs.joinpath(dir, ".git")) then
			break
		end
	end
	p.version = p.version or read(fs.joinpath(p.root, ".python-version")):match("^(%d+%.%d+)")
end

local locks = {
	{ "bun.lock", "bun" },
	{ "bun.lockb", "bun" },
	{ "pnpm-lock.yaml", "pnpm" },
	{ "yarn.lock", "yarn" },
	{ "package-lock.json", "npm" },
}
local function javascript(p, dirs)
	for _, dir in ipairs(dirs) do
		local modules = fs.joinpath(dir, "node_modules")
		if exists(modules) then
			p.modules = p.modules or modules
		end
		local bin = fs.joinpath(modules, ".bin")
		if vim.fn.isdirectory(bin) == 1 then
			table.insert(p.bins, bin)
		end
		local ts = fs.joinpath(modules, "typescript/lib")
		if not p.tsdk and exists(fs.joinpath(ts, "tsserver.js")) then
			p.tsdk = ts
		end
		for _, lock in ipairs(locks) do
			if exists(fs.joinpath(dir, lock[1])) then
				p.workspace, p.manager = dir, lock[2]
				break
			end
		end
		if p.manager then
			break
		end
	end
	p.manager = p.manager or read(fs.joinpath(p.root, "package.json")):match('"packageManager"%s*:%s*"([%w]+)@')
	if p.manager == "bun" then
		p.kind = "bun"
	end
	p.version = runtime(p.kind)
end

local function find(start, ft, root_only)
	local dirs, rule, marker, repo = {}
	local dir = fs.normalize(uv.fs_realpath(start) or start, { plain = true })
	local home = fs.normalize(uv.os_homedir())
	while dir and dir ~= home do
		if not rule then
			rule, marker = match(dir, ft)
		end
		if root_only then
			if rule or exists(fs.joinpath(dir, "Makefile")) or exists(fs.joinpath(dir, "lua")) then
				return dir
			end
			if exists(fs.joinpath(dir, ".git")) then
				return dir
			end
		end
		if rule then
			table.insert(dirs, dir)
		end
		if exists(fs.joinpath(dir, ".git")) then
			repo = dir
			break
		end
		local parent = fs.dirname(dir)
		if parent == dir then
			break
		end
		dir = parent
	end
	if not root_only then
		return dirs, rule, marker, repo
	end
end

function M.root(start)
	return find(start, nil, true)
end

function M.detect(start, ft)
	local dirs, rule, marker, repo = find(start, ft)
	if not rule then
		-- Even a checkout with markers only in subdirectories has a trust scope.
		return nil, repo
	end
	local p = { root = dirs[1], repo = repo or dirs[1], kind = rule[1], marker = marker, bins = {} }
	p.trusted = read(trust_file(p.repo)) == p.repo
	if not repo then
		-- A non-Git project may not inject executables from outside its trusted root.
		dirs = { p.root }
	end
	if p.kind == "py" then
		python(p, dirs)
	elseif p.kind == "node" then
		javascript(p, dirs)
	else
		if rule.bin and vim.fn.isdirectory(fs.joinpath(p.root, rule.bin)) == 1 then
			p.bins[1] = fs.joinpath(p.root, rule.bin)
		end
		if rule.version then
			local value = read(fs.joinpath(p.root, rule.version[1]))
			p.version = ("\n" .. value):match(rule.version[2] or "^%s*([%w.-]+)")
		end
	end
	p.label = p.kind .. (p.version and " " .. p.version:sub(1, 16) or "")
	return p
end

-- Remove only entries this integration inserted, even in a nested shell.
function M.detach()
	local paths = vim.split(vim.env.PATH or "", sep, { plain = true })
	for _, bin in ipairs(vim.split(vim.env.DOT_PROJECT_PATH or "", sep, { plain = true, trimempty = true })) do
		for i, item in ipairs(paths) do
			if item == bin then
				table.remove(paths, i)
				break
			end
		end
	end
	local venv = vim.env.VIRTUAL_ENV
	if venv == vim.env.DOT_PROJECT_VENV then
		venv = nil
	end
	vim.env.PATH, vim.env.VIRTUAL_ENV = table.concat(paths, sep), venv
	vim.env.DOT_PROJECT_PATH, vim.env.DOT_PROJECT_VENV, vim.env.PULSE_PROJECT = nil, nil, nil
end

function M.environment(p)
	local path, manual = vim.env.PATH or "", vim.env.VIRTUAL_ENV
	local bins, venv, label = {}, nil, nil
	if p and not (p.kind == "py" and (manual or vim.env.CONDA_PREFIX)) then
		label = p.label
		if p.trusted then
			local original = vim.split(path, sep, { plain = true })
			for _, bin in ipairs(p.bins) do
				if not bin:find(sep, 1, true) and not vim.tbl_contains(original, bin) then
					table.insert(bins, bin)
				end
			end
			if p.venv and not p.venv:find(sep, 1, true) then
				venv = p.venv
			end
		end
	end
	local prefix = table.concat(bins, sep)
	return {
		PATH = prefix == "" and path or prefix .. sep .. path,
		VIRTUAL_ENV = manual or venv or "",
		DOT_PROJECT_VENV = venv or "",
		DOT_PROJECT_PATH = prefix,
		PULSE_PROJECT = label or "",
	}
end
return M
