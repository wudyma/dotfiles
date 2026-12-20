-- Only map these keys in a Linux Rex terminal with the user commands installed.
if vim.fn.has("linux") == 0 or (not vim.env.REX_BLOCK and vim.env.TERM_PROGRAM ~= "rex") then
	return
end

local function launch(cmd, target)
	if not target or target == "" then
		vim.notify("No file to open", vim.log.levels.WARN)
		return
	end
	if not target:match("^https?://") and vim.fn.filereadable(target) ~= 1 then
		vim.notify("File not found: " .. target, vim.log.levels.WARN)
		return
	end
	vim.system({ cmd, "--", target }, { text = true }, function(result)
		if result.code ~= 0 then
			vim.schedule(function()
				vim.notify(vim.trim((result.stderr or "") .. "\n" .. (result.stdout or "")), vim.log.levels.ERROR)
			end)
		end
	end)
end

local function latex_pdf()
	local source = vim.api.nvim_buf_get_name(0)
	if source == "" then
		return
	end
	for _, line in ipairs(vim.api.nvim_buf_get_lines(0, 0, 20, false)) do
		local root = line:match("^%s*%%%s*!%s*[Tt][Ee][Xx]%s+[Rr]oot%s*=%s*(.-)%s*$")
		if root then
			source = vim.fs.abspath(vim.fs.joinpath(vim.fs.dirname(source), root))
			break
		end
	end
	local dir = vim.fs.dirname(source)
	local name = vim.fn.fnamemodify(source, ":t:r") .. ".pdf"
	for _, folder in ipairs({ "", "build", "out", "output" }) do
		local path = vim.fs.joinpath(dir, folder, name)
		if vim.fn.filereadable(path) == 1 then
			return path
		end
	end
	vim.notify("Compile " .. name .. " first, or set % !TeX root = main.tex", vim.log.levels.WARN)
end

local function map(keys, label, callback)
	vim.keymap.set("n", "<leader>" .. keys, callback, { desc = label, silent = true })
end
if vim.fn.executable("preview") == 1 then
	map("fp", "Live preview saved file", function()
		launch("preview", vim.api.nvim_buf_get_name(0))
	end)
	map("lp", "Live preview compiled PDF", function()
		local file = latex_pdf()
		if file then launch("preview", file) end
	end)
end
if vim.fn.executable("ropen") == 1 then
	map("fo", "Open saved file on Rex client", function()
		launch("ropen", vim.api.nvim_buf_get_name(0))
	end)
	map("fu", "Open path or URL under cursor", function()
		local url = vim.fn.expand("<cWORD>"):match("https?://[^%s<>%]%)]*")
		local path = vim.fn.expand("<cfile>")
		if not url and path ~= "" and not path:match("^/") then
			path = vim.fs.joinpath(vim.fn.expand("%:p:h"), path)
		end
		launch("ropen", url or path)
	end)
end
