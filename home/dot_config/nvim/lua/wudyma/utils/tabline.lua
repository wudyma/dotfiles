local M = {}

-- Truncate by display cells, never by UTF-8 byte offset.
function M.shorten(name, width, tail)
	if vim.fn.strwidth(name) <= width then
		return name
	end
	local result = ""
	local count = vim.fn.strchars(name, true)
	for i = 1, count do
		local char = vim.fn.strcharpart(name, tail and count - i or i - 1, 1, true)
		local next_text = tail and char .. result or result .. char
		if vim.fn.strwidth(next_text .. "…") > width then
			break
		end
		result = next_text
	end
	return tail and "…" .. result or result .. "…"
end

-- Keep the extension and distinguishing suffixes such as ".test.ts".
function M.filename(name, width)
	if vim.fn.strwidth(name) <= width or width < 7 then
		return M.shorten(name, width)
	end
	-- Avoid partial compound extensions like "…st.ts" when "…test.ts" fits.
	local compound = name:match("%.([%w]+%.[%w]+)$")
	local tail_width = math.min(10, math.ceil(width / 2))
	if compound and #compound <= 9 and width >= #compound + 4 then
		tail_width = math.max(tail_width, #compound + 1)
	end
	local tail = M.shorten(name, tail_width, true)
	if compound and tail == "…." .. compound then
		tail = "…" .. compound
	end
	local head = M.shorten(name, width - vim.fn.strwidth(tail) + 1)
	return head:gsub("…$", "") .. tail
end

---Get file icon using MiniIcons with fallback
---@param filename string
---@return string icon, string hl
function M.get_icon(filename)
	if MiniIcons and MiniIcons.get then
		return MiniIcons.get("file", filename)
	end
	return "", "Normal"
end

-- Resolve collisions before fitting neighbours so labels stay stable on resize.
-- Two tabs showing the same buffer need no extra directory.
local function tab_files()
	local files = {}
	for i, tab in ipairs(vim.api.nvim_list_tabpages()) do
		local buf = vim.api.nvim_win_get_buf(vim.api.nvim_tabpage_get_win(tab))
		local path = vim.api.nvim_buf_get_name(buf)
		files[i] = { buf = buf, path = path, label = vim.fs.basename(path), dir = vim.fs.dirname(path) }
	end
	local expanded
	repeat
		local seen, duplicates = {}, {}
		for _, file in ipairs(files) do
			local name = file.label
			if seen[name] and seen[name] ~= file.buf then
				duplicates[name] = true
			end
			seen[name] = file.buf
		end
		expanded = false
		for _, file in ipairs(files) do
			if duplicates[file.label] and file.path ~= "" and vim.fs.dirname(file.dir) ~= file.dir then
				file.label = vim.fs.basename(file.dir) .. package.config:sub(1, 1) .. file.label
				file.dir = vim.fs.dirname(file.dir)
				expanded = true
			end
		end
	until not expanded
	return files
end

local function get_buf_info(file)
	local bufnr, bufname = file.buf, file.path
	local buftype = vim.bo[bufnr].buftype
	local filetype = vim.bo[bufnr].filetype

	-- Handle special buffer types
	if buftype == "terminal" then
		return "[Terminal]", ""
	end

	if filetype == "oil" then
		local dir = bufname:gsub("^oil://", "")
		dir = vim.fn.fnamemodify(dir, ":~")
		return M.shorten(dir, 20, true), ""
	end

	if bufname == "" then
		return "[No Name]", ""
	end

	local filename = vim.fn.fnamemodify(bufname, ":t")
	local icon = M.get_icon(filename)

	return M.filename(file.label, 20), icon
end

-- The active filename must stay visible even when the tab bar overflows.
-- A split can change the current file without changing the tab number.
function M.shows_filename()
	return vim.o.showtabline > 0
		and vim.fn.tabpagenr("$") > 1
		and vim.bo.buftype == ""
		and vim.o.tabline:find("wudyma.utils.tabline", 1, true) ~= nil
end

local function render_tab(file, tabnr, active, limit)
	local name, icon = get_buf_info(file)
	local title = (icon ~= "" and icon .. " " or "") .. name
	local modified = vim.bo[file.buf].modified
	local group = active and "%#TabLineSel#" or "%#TabLine#"
	local mark = active and "%#PulseTabModified#" or "%#PulseModified#"
	local chip = active and vim.g.colors_name == "github_dark_default"
	local prefix = chip and "%#PulseTabEdge#" .. group or group .. " "
	local suffix = chip and "%#PulseTabEdge#" or " "
	local padding = modified and 4 or 2
	if chip and tabnr == 1 then
		prefix = "%#TabLineFill# " .. prefix
		padding = padding + 1
	end
	title = M.shorten(title, math.max(1, limit - padding))
	local width = vim.fn.strwidth(title) + padding
	local label = title:gsub("%%", "%%%%") .. (modified and mark .. " ●" or "")
	return string.format("%%%dT%s%s%s%%T", tabnr, prefix, label, suffix), width
end

function M.render()
	local files = tab_files()
	local current, count = vim.fn.tabpagenr(), #files
	local first, last = current, current
	local active, width = render_tab(files[current], current, true, vim.o.columns - 4)
	local parts = { active }
	-- Reserve two cells on each hidden side. Build only the visible neighbours.
	local function append(n)
		local tab, size = render_tab(files[n], n, false, vim.o.columns)
		local left, right = math.min(first, n), math.max(last, n)
		local overflow = (left > 1 and 2 or 0) + (right < count and 2 or 0)
		if width + size + overflow <= vim.o.columns then
			table.insert(parts, n < current and 1 or #parts + 1, tab)
			width, first, last = width + size, left, right
		end
	end
	-- Stop expanding a side as soon as its next tab no longer fits.
	local left, right = current - 1, current + 1
	while left >= 1 or right <= count do
		if left >= 1 then
			append(left)
			left = first == left and left - 1 or 0
		end
		if right <= count then
			append(right)
			right = last == right and right + 1 or count + 1
		end
	end
	if first > 1 then
		table.insert(parts, 1, "%#TabLine#‹ ")
	end
	if last < count then
		table.insert(parts, "%#TabLine# ›")
	end
	return table.concat(parts) .. "%#TabLineFill#"
end

return M
