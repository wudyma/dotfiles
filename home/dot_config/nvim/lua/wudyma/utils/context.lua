local project = require("wudyma.utils.project")
local M = {}

local function copy(text)
	vim.fn.setreg("+", text)
	vim.notify("Copied to clipboard")
end

local function filename(absolute)
	local path = vim.api.nvim_buf_get_name(0)
	if path == "" or vim.bo.buftype ~= "" then
		vim.notify("Select a file buffer first", vim.log.levels.WARN)
		return
	end
	path = project.normalize(path)
	if not absolute then
		path = vim.fs.relpath(project.root(), path) or path
	end
	return path
end

local function location(first, last, absolute)
	local path = filename(absolute)
	if path then
		return path .. ":" .. first .. (last and last ~= first and "-" .. last or "")
	end
end

local function copy_path(absolute)
	local path = location(vim.fn.line("."), nil, absolute)
	if path then
		copy(path)
	end
end

function M.relative()
	copy_path(false)
end

function M.absolute()
	copy_path(true)
end

local function block(path, lang, lines)
	local text = table.concat(lines, "\n")
	local length = 3
	for ticks in text:gmatch("`+") do
		length = math.max(length, #ticks + 1)
	end
	local fence = string.rep("`", length)
	copy(table.concat({ path, "", fence .. lang, text, fence }, "\n"))
end

function M.selection()
	local a, b = vim.fn.getpos("v"), vim.fn.getpos(".")
	local path = location(math.min(a[2], b[2]), math.max(a[2], b[2]))
	if not path then
		return
	end
	local lines = vim.fn.getregion(a, b, { type = vim.fn.mode(), exclusive = vim.o.selection == "exclusive" })
	vim.cmd.normal({ vim.keycode("<Esc>"), bang = true })
	local languages = { typescriptreact = "tsx", javascriptreact = "jsx", typescript = "ts", javascript = "js" }
	block(path, languages[vim.bo.filetype] or vim.bo.filetype, lines)
end

function M.diagnostics()
	local path = filename()
	if not path then
		return
	end
	local items = vim.diagnostic.get(0)
	if #items == 0 then
		vim.notify("No diagnostics in this buffer")
		return
	end
	table.sort(items, function(a, b)
		return a.lnum < b.lnum or (a.lnum == b.lnum and a.col < b.col)
	end)
	local lines = {}
	for _, item in ipairs(items) do
		local source = item.source or "LSP"
		local code = item.code and " " .. item.code or ""
		table.insert(
			lines,
			("%s:%d:%d %s [%s%s] %s"):format(
				path,
				item.lnum + 1,
				item.col + 1,
				vim.diagnostic.severity[item.severity],
				source,
				code,
				item.message
			)
		)
	end
	copy(table.concat(lines, "\n"))
end

function M.current_hunk()
	local line = vim.fn.line(".")
	for _, hunk in ipairs(require("gitsigns").get_hunks(0) or {}) do
		local start = math.max(hunk.added.start, 1)
		if line >= start and line < start + math.max(hunk.added.count, 1) then
			return hunk
		end
	end
	vim.notify("No unstaged change here")
end

function M.hunk()
	local hunk = M.current_hunk()
	if not hunk then
		return
	end
	local first = math.max(hunk.added.start, 1)
	local path = location(first, first + math.max(hunk.added.count, 1) - 1)
	if path then
		block(path, "diff", vim.list_extend({ hunk.head }, hunk.lines))
	end
end

return M
