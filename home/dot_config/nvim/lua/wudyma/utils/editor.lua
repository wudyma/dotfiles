---@class utils.editor
local M = {}

local project = require("wudyma.utils.project")

--- Check if a file exists
---@param filepath string
---@return boolean
local function file_exists(filepath)
	local stat = vim.uv.fs_stat(filepath)
	return stat ~= nil and stat.type == "file"
end

-- The editable buffer can also be open in a split. Only override its keys
-- while the package window has focus, including when returning to the float.
local function package_keys(buf, win)
	local group = vim.api.nvim_create_augroup("PackageJsonFloat" .. win, {})
	local saved = {}
	local function close()
		vim.api.nvim_win_close(win, false)
	end
	local function enter()
		if vim.api.nvim_get_current_win() ~= win or next(saved) then
			return
		end
		for _, key in ipairs({ "q", "<Esc>" }) do
			saved[key] = vim.fn.maparg(key, "n", false, true)
			vim.keymap.set("n", key, close, { buffer = buf, silent = true })
		end
	end
	local function leave()
		for key, prior in pairs(saved) do
			if vim.fn.maparg(key, "n", false, true).callback == close then
				vim.keymap.del("n", key, { buffer = buf })
				if prior.buffer == 1 then
					vim.fn.mapset("n", false, prior)
				end
			end
		end
		saved = {}
	end
	vim.api.nvim_create_autocmd({ "WinEnter", "BufEnter" }, { group = group, buffer = buf, callback = enter })
	vim.api.nvim_create_autocmd({ "WinLeave", "BufLeave" }, { group = group, buffer = buf, callback = leave })
	vim.api.nvim_create_autocmd("WinClosed", {
		group = group,
		pattern = tostring(win),
		callback = function()
			vim.api.nvim_del_augroup_by_id(group)
		end,
	})
	enter()
end

--- Open package.json in a floating window with 80% width and height
function M.open_package_json()
	local root = project.root()
	local package_json = root .. "/package.json"

	if not file_exists(package_json) then
		vim.notify("package.json not found in project root: " .. root, vim.log.levels.WARN)
		return
	end

	-- Calculate 80% dimensions
	local width = math.floor(vim.o.columns * 0.8)
	local height = math.floor(vim.o.lines * 0.8)

	-- Center the window
	local col = math.max(0, math.floor((vim.o.columns - width - 2) / 2))
	local row = math.max(0, math.floor((vim.o.lines - height - 2) / 2))

	-- Create buffer and load file
	local buf = vim.fn.bufadd(package_json)
	vim.fn.bufload(buf)

	-- Create floating window
	local win = vim.api.nvim_open_win(buf, true, {
		relative = "editor",
		width = width,
		height = height,
		col = col,
		row = row,
		style = "minimal",
		border = "rounded",
		title = " package.json ",
		title_pos = "center",
	})

	-- Set window options
	vim.wo[win].winblend = 0
	vim.wo[win].winhighlight = "FloatBorder:PulseActiveBorder,CursorLine:PulseSelection"
	vim.wo[win].cursorline = true

	package_keys(buf, win)
end

--- Delete all listed buffers that are not shown in any window
function M.delete_hidden_buffers()
	local visible_bufs = {}
	for _, win in ipairs(vim.api.nvim_list_wins()) do
		visible_bufs[vim.api.nvim_win_get_buf(win)] = true
	end

	local deleted = 0
	local skipped = 0
	for _, buf in ipairs(vim.api.nvim_list_bufs()) do
		if vim.bo[buf].buflisted and not visible_bufs[buf] then
			if vim.bo[buf].modified then
				skipped = skipped + 1
			else
				vim.api.nvim_buf_delete(buf, {})
				deleted = deleted + 1
			end
		end
	end

	local msg = "Deleted " .. deleted .. " hidden buffer" .. (deleted == 1 and "" or "s")
	if skipped > 0 then
		msg = msg .. " (" .. skipped .. " skipped, unsaved changes)"
	end
	vim.notify(msg, vim.log.levels.INFO)
end

--- Enable or disable the current buffer's formatter
function M.toggle_formatter()
	local bufnr = vim.api.nvim_get_current_buf()
	local disabled = vim.b[bufnr].disable_autoformat

	if disabled then
		vim.b[bufnr].disable_autoformat = false
		vim.notify("Formatter enabled for this buffer", vim.log.levels.INFO)
	else
		vim.b[bufnr].disable_autoformat = true
		vim.notify("Formatter disabled for this buffer", vim.log.levels.WARN)
	end
end

return M
