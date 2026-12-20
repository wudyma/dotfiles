---@class utils.lualine
local M = {}
local tabs = require("wudyma.utils.tabline")

-- Leave space for the path at 72 columns, up to Starship's 19-cell limit.
-- Lualine escapes % before calling fmt, so measure the unescaped text.
function M.branch(branch, available)
	local name = branch:gsub("%%%%", "%%")
	local width = math.min(available or 19, 19, math.max(12, vim.o.columns - 60))
	local label = tabs.shorten(name, width)
	return label:gsub("%%", "%%%%"), vim.fn.strwidth(label)
end

-- Lualine draws a/b/c before x/y/z. Reserve the right-hand counters first,
-- then measure the actual mode, branch and project shown in this redraw.
function M.layout()
	local layout = {}
	local room, diagnostics, diff, show_progress
	local severity = vim.diagnostic.severity

	-- Include one space per counter and the final right padding.
	local function counter_width(counts, symbol_width)
		local width = 0
		for _, count in pairs(counts) do
			if count > 0 then
				width = width + 1 + symbol_width + #tostring(count)
			end
		end
		return width > 0 and width + 1 or 0
	end

	function layout.mode(mode)
		local columns = vim.o.columns
		-- Reserve enough digits for the whole file and ordinary cursor motion.
		local position = #tostring(vim.fn.line("$")) + 1 + math.max(3, #tostring(vim.fn.charcol(".")))
		room = columns - position - 4 -- location and path padding
		if vim.fn.reg_recording() ~= "" then
			room = room - 5
		end
		local counts = vim.diagnostic.count(0)
		diagnostics = { error = counts[severity.ERROR], warn = counts[severity.WARN] }
		if columns >= 48 then
			diagnostics.info, diagnostics.hint = counts[severity.INFO], counts[severity.HINT]
			if room - counter_width(diagnostics, 2) < 20 then
				diagnostics.info, diagnostics.hint = nil, nil
			end
		end
		room = room - counter_width(diagnostics, 2)
		if room < 24 then
			mode = mode:sub(1, 1)
		end
		room = room - #mode - 4 -- diamond, space and padding
		return "◇ " .. mode
	end

	function layout.branch(branch)
		-- Keep 16 cells for the file and its markers, plus the two caps and icon.
		local label, width = M.branch(branch, math.max(6, room - 20))
		if label ~= "" then
			room = room - 4 - width
		end
		return label
	end

	function layout.root(root)
		local width = vim.fn.strwidth((root:gsub("%%%%", "%%"))) + 2
		if root == "" or room - width < 24 then
			return ""
		end
		room = room - width
		return root
	end

	function layout.path_width(icon_width)
		local space = room - icon_width
		local git = vim.b.gitsigns_status_dict
		diff = nil
		if vim.o.columns >= 72 and git then
			local changes = { added = git.added, modified = git.changed, removed = git.removed }
			local width = counter_width(changes, 1)
			if space - width >= 16 then
				diff = changes
				space = space - width
			end
		end
		show_progress = vim.o.columns >= 90 and space >= 25
		return space - (show_progress and 5 or 0)
	end

	function layout.diagnostics()
		return diagnostics
	end

	function layout.diff()
		return diff
	end

	function layout.progress()
		return show_progress
	end

	return layout
end

-- Root detection markers (similar to LazyVim)
local root_patterns = { ".git", "lua", "package.json", "Makefile", "Cargo.toml", "go.mod", "pyproject.toml" }

--- Get the current working directory (normalized)
---@return string
local function get_cwd()
	return vim.uv.cwd() or vim.fn.getcwd()
end

--- Normalize a path (resolve symlinks, ensure consistent format)
---@param path string
---@return string
local function normalize(path)
	if path:sub(1, 1) == "~" then
		path = vim.fn.expand(path)
	end
	path = vim.uv.fs_realpath(path) or path
	return vim.fs.normalize(path)
end

--- Find the project root directory
---@return string
local function get_root()
	local path = vim.api.nvim_buf_get_name(0)
	if path == "" then
		path = get_cwd()
	end
	path = vim.fs.dirname(path)

	-- Try to find root using vim.fs.find
	local root = vim.fs.find(root_patterns, { path = path, upward = true })[1]
	if root then
		return normalize(vim.fs.dirname(root))
	end

	-- Fallback to cwd
	return normalize(get_cwd())
end

-- With multiple tabs, keep the directory here and the file in the tab.
-- The read-only indicator remains available in either layout.
---@param opts? {relative: "cwd"|"root", modified_hl: string?, directory_hl: string?, filename_hl: string?, modified_sign: string?, readonly_icon: string?, length: number?, file_icon: boolean?, width: fun(icon_width:integer):integer}
function M.pretty_path(opts)
	opts = vim.tbl_extend("force", {
		relative = "cwd",
		modified_hl = "MatchParen",
		directory_hl = "",
		filename_hl = "Bold",
		modified_sign = "",
		readonly_icon = " 󰌾 ",
		length = 3,
	}, opts or {})

	return function()
		local path = vim.fn.expand("%:p") --[[@as string]]
		local in_tab = tabs.shows_filename()
		local icon, icon_hl = "", ""
		if opts.file_icon and vim.o.columns >= 60 and not in_tab and vim.bo.filetype ~= "" and path ~= "" then
			icon, icon_hl = tabs.get_icon(vim.fs.basename(path))
			if icon ~= "" then
				icon = icon .. " "
			end
		end
		local width = opts.width and opts.width(vim.fn.strwidth(icon)) or vim.o.columns - 30

		if path == "" then
			return ""
		end

		-- Normalize path
		path = normalize(path)

		local root = opts.relative == "root" and get_root() or normalize(get_cwd())
		path = vim.fs.relpath(root, path) or path

		-- Split path into segments
		local sep = package.config:sub(1, 1)
		local parts = vim.split(path, "[\\/]")

		-- Truncate if too many segments (when length > 0)
		if opts.length > 0 and #parts > opts.length then
			local truncated = { parts[1], "…" }
			for i = #parts - opts.length + 2, #parts do
				table.insert(truncated, parts[i])
			end
			parts = truncated
		end

		local compact = vim.o.columns < 72
		local readonly = vim.bo.readonly or not vim.bo.modifiable
		width = width - (readonly and vim.fn.strwidth(opts.readonly_icon) or 0)
		width = width - (not in_tab and vim.bo.modified and vim.fn.strwidth(opts.modified_sign) or 0)
		local dir, filename = "", parts[#parts]
		filename = tabs.filename(filename, math.max(1, width))
		local available = width - (in_tab and 0 or vim.fn.strwidth(filename))
		if #parts > 1 and not compact and available >= 4 then
			dir = table.concat(vim.list_slice(parts, 1, #parts - 1), sep) .. sep
			dir = tabs.shorten(dir, math.min(available, math.floor(vim.o.columns / 3)), true)
		end

		local function highlight(group, text)
			if text == "" then
				return ""
			end
			local escaped = text:gsub("%%", "%%%%")
			if not group or group == "" then
				return escaped
			end
			return "%#" .. group .. "#" .. escaped .. "%#lualine_c_normal#"
		end

		local result = highlight(icon_hl, icon) .. highlight(opts.directory_hl, dir)
		if not in_tab then
			result = result .. highlight(opts.filename_hl, filename)
			if vim.bo.modified then
				result = result .. highlight(opts.modified_hl, opts.modified_sign)
			end
		end
		if readonly then
			result = result .. opts.readonly_icon
		end
		return result
	end
end

---@param opts? {cwd:false, subdirectory: true, parent: true, other: true, icon?:string}
function M.root_dir(opts)
	opts = vim.tbl_extend("force", {
		cwd = false,
		subdirectory = true,
		parent = true,
		other = true,
		icon = "󱉭 ",
		color = function()
			return { fg = Snacks.util.color("Special") }
		end,
	}, opts or {})

	local function get()
		local cwd = normalize(get_cwd())
		local root = get_root()
		local name = vim.fs.basename(root)

		if root == cwd then
			-- root is cwd
			return opts.cwd and name
		elseif root:find(cwd, 1, true) == 1 then
			-- root is subdirectory of cwd
			return opts.subdirectory and name
		elseif cwd:find(root, 1, true) == 1 then
			-- root is parent directory of cwd
			return opts.parent and name
		else
			-- root and cwd are not related
			return opts.other and name
		end
	end

	return {
		function()
			local name = vim.o.columns >= 90 and get()
			return name and (opts.icon or "") .. (name:gsub("%%", "%%%%")) or ""
		end,
		color = opts.color,
	}
end

--- Shows the register a macro is currently being recorded into.
--- Pair with "RecordingEnter"/"RecordingLeave" in lualine's `options.refresh.events`
--- so it appears and disappears without waiting for the refresh timer.
---@param opts? {icon?:string, color?:table|fun():table}
function M.macro_recording(opts)
	opts = vim.tbl_extend("force", {
		icon = "󰑋 ",
		color = function()
			return { fg = Snacks.util.color("DiagnosticError"), gui = "bold" }
		end,
	}, opts or {})

	return {
		function()
			return opts.icon .. vim.fn.reg_recording()
		end,
		cond = function()
			return vim.fn.reg_recording() ~= ""
		end,
		color = opts.color,
	}
end

return M
