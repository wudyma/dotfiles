local config = vim.env.DOTFILES_NVIM
vim.opt.runtimepath:prepend(config)
vim.opt.runtimepath:append(config .. "/after")
local project = require("wudyma.utils.project")
local path, venv = vim.env.PATH, vim.env.VIRTUAL_ENV
local repo = vim.fn.getcwd() .. "/repo [中]=one"
local course = repo .. "/course"
local py = course .. "/examples"

local function touch(file)
	vim.fn.mkdir(vim.fs.dirname(file), "p")
	vim.fn.writefile({}, file)
end

vim.fn.mkdir(repo .. "/.git", "p")
touch(repo .. "/bun.lock")
touch(repo .. "/node_modules/typescript/lib/tsserver.js")
touch(repo .. "/pyproject.toml")
touch(course .. "/package.json")
touch(py .. "/uv.lock")
touch(py .. "/src/model.py")
vim.fn.mkdir(py .. "/.venv/bin", "p")
assert(vim.uv.fs_symlink("/bin/true", py .. "/.venv/bin/python"))

local report
vim.notify = function(msg)
	report = msg
end
local function check(file, ft, root, expected)
	vim.cmd.edit(vim.fn.fnameescape(file))
	vim.bo.filetype = ft
	assert(project.root() == root, project.root())
	project.info()
	assert(report:find(expected, 1, true), report)
	assert(vim.env.PATH == path and vim.env.VIRTUAL_ENV == venv)
end

check(py .. "/src/model.py", "python", py, "Local .venv: " .. py .. "/.venv/bin/python")
for _, name in ipairs({ "ty", "ruff" }) do
	local server = vim.lsp.config[name]
	assert(vim.fs.root(0, server.root_markers) == py, name)
	assert(type(server.cmd) ~= "function" and not server.cmd_env)
end
check(course .. "/index.ts", "typescript", course, "Local TypeScript SDK: " .. repo .. "/node_modules/typescript/lib")
assert(vim.lsp.config.vtsls.settings.vtsls.autoUseWorkspaceTsdk)
check(repo .. "/other.py", "python", repo, "Local .venv: not found")
check(py .. "/src/model.py", "python", py, "VIRTUAL_ENV: " .. venv)
