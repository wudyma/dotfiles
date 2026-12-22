local project = dofile(vim.fs.joinpath(vim.fs.dirname(arg[0]), "project.lua"))
project.detach()
local dir, action = arg[1], arg[2]
local p = project.detect(dir)
if action == "trust" or action == "untrust" then
	if not p then
		error("No project found")
	end
	project.trust(p, action == "trust")
	p.trusted = action == "trust"
	io.stderr:write(action .. " " .. p.repo .. "\n")
elseif action and action ~= "" then
	error("Usage: project-env [trust|untrust]")
end

-- A fixed set of plain values. Shells never evaluate the output as code.
for key, value in pairs(project.environment(p)) do
	assert(not value:find("[\r\n]"), "Unsupported newline in path")
	io.write(key, "=", value, "\n")
end
