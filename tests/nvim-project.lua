-- Simulate a Neovim launched from the auto-activated Python subproject.
local project = require("wudyma.utils.project")
local package_dir = vim.env.COURSE
local py = package_dir .. "/examples"
local repo = vim.fs.dirname(package_dir)
local bin = py .. "/.venv/bin"
vim.fn.mkdir(repo .. "/node_modules/typescript/lib", "p")
vim.fn.writefile({}, repo .. "/node_modules/typescript/lib/tsserver.js")
vim.uv.fs_symlink("/bin/true", bin .. "/ruff")

local path = vim.env.PATH
vim.env.PATH = bin .. ":" .. path
vim.env.DOT_PROJECT_PATH = bin
vim.env.DOT_PROJECT_VENV = py .. "/.venv"
vim.env.VIRTUAL_ENV = vim.env.DOT_PROJECT_VENV
project.setup()
assert(vim.env.PATH == path and not vim.env.VIRTUAL_ENV)

local spawn
vim.lsp.rpc.start = function(cmd, _, opts)
	spawn = { cmd = cmd, opts = opts }
end
for _, name in ipairs({ "ruff", "ty" }) do
	local start = vim.lsp.config[name].cmd
	start({}, { root_dir = py })
	assert(spawn.opts.env.VIRTUAL_ENV == py .. "/.venv")
	assert(spawn.cmd[1] == bin .. "/ruff" or name == "ty")
	start({}, { root_dir = repo })
	assert(not spawn.opts.env.VIRTUAL_ENV)
	assert(spawn.cmd[1] ~= bin .. "/ruff")
end

local report
vim.notify = function(msg)
	report = msg
end
local function check(file, ft, expected)
	vim.cmd.edit(vim.fn.fnameescape(file))
	vim.bo.filetype = ft
	project.info()
	assert(report:find(expected, 1, true), report)
end
check(py .. "/src/model.py", "python", "Packages: no installed packages found")
check(package_dir .. "/index.ts", "typescript", "TypeScript SDK: " .. repo .. "/node_modules/typescript/lib")
check(py .. "/src/model.py", "python", "Python: " .. bin .. "/python")
