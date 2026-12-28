local project = dofile(vim.fs.joinpath(vim.fs.dirname(arg[0]), "project.lua"))
project.detach()
local dir, action = arg[1], arg[2]
local p, repo = project.detect(dir)
if action == "trust" or action == "untrust" then
	local root = p and p.repo or repo
	if not root then
		error("No project found")
	end
	project.trust(root, action == "trust")
	if p then
		p.trusted = action == "trust"
	end
	io.stderr:write(action .. " " .. root .. "\n")
elseif action and action ~= "" then
	error("Usage: project-env [trust|untrust]")
end

-- A fixed set of plain values. Shells never evaluate the output as code.
for key, value in pairs(project.environment(p)) do
	assert(not value:find("[\r\n]"), "Unsupported newline in path")
	io.write(key, "=", value, "\n")
end
