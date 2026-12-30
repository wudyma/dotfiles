local p = require("wudyma.config.palette")
local M = {}

-- The picker input and list share a frame. Move the accent only when
-- focus crosses into the preview, not when moving between input and list.
function M.focus_preview(active)
	-- FloatBorder is remapped by each window's winhighlight.
	local strong, quiet = "PulseActiveBorder", "PulseInactiveBorder"
	vim.api.nvim_set_hl(0, "PulseListBorder", { link = active and quiet or strong })
	vim.api.nvim_set_hl(0, "PulsePreviewBorder", { link = active and strong or quiet })
end

function M.in_preview()
	return vim.bo.filetype == "snacks_picker_preview" or vim.w.oil_preview == true
end

-- Keep GitHub's plugin support and let the terminal supply the canvas.
function M.apply()
	for i, color in ipairs(p.ansi) do
		vim.g["terminal_color_" .. (i - 1)] = color
	end
	local function paint(groups, style)
		for group in groups:gmatch("%S+") do
			vim.api.nvim_set_hl(0, group, style)
		end
	end

	paint("Normal NormalNC", { fg = p.text })
	-- Let the terminal draw the background. Blending would expose text underneath.
	paint("NormalFloat", { link = "Normal" })
	paint("Pmenu BlinkCmpMenu BlinkCmpDoc BlinkCmpSignatureHelp TinyCmdlineNormal", { link = "NormalFloat" })
	paint("PulseInactiveBorder FloatBorder WinSeparator", { fg = p.edge })
	paint("SnacksPickerBorder BlinkCmpDocBorder BlinkCmpSignatureHelpBorder", { link = "PulseInactiveBorder" })
	paint("PulseActiveBorder", { fg = p.line })
	paint("TinyCmdlineBorder BlinkCmpMenuBorder", { link = "PulseActiveBorder" })
	paint("SnacksPickerBoxBorder", { link = "PulseListBorder" })
	paint("SnacksPickerPreviewBorder", { link = "PulsePreviewBorder" })
	M.focus_preview(M.in_preview())
	paint("FloatTitle Title Directory", { fg = p.path, bold = true })
	paint("TinyCmdlineTitle SnacksPickerTitle", { link = "FloatTitle" })
	for _, level in ipairs({ "Error", "Warn", "Info", "Debug", "Trace" }) do
		-- Leave severity on the notification icon and title.
		paint("SnacksNotifierBorder" .. level, { link = "PulseInactiveBorder" })
	end
	paint("SnacksPickerInputCursorLine", { link = "NormalFloat" })
	paint("LineNr FoldColumn", { fg = p.gutter })
	paint("NonText Whitespace", { fg = p.edge })
	paint("CursorLine", { bg = p.panel })
	paint("CursorLineNr", { fg = p.path, bold = true })
	paint("PulseFocus", { fg = p.signal, bold = true })
	paint("SnacksPickerPrompt TinyCmdlineSymbol", { link = "PulseFocus" })
	paint("Cursor lCursor", { fg = p.surface, bg = p.signal })
	paint("Visual PmenuSel PulseSelection BlinkCmpMenuSelection", { bg = p.selection })
	paint("SnacksPickerListCursorLine SnacksPickerPreviewCursorLine", { link = "PulseSelection" })
	paint("Search", { fg = p.path, bg = p.selection })
	paint("SnacksPickerMatch PmenuMatch", { fg = p.path, bold = true })
	paint("PmenuMatchSel", { fg = p.signal, bg = p.selection, bold = true })
	paint("IncSearch CurSearch", { fg = p.surface, bg = p.signal, bold = true })
	paint("MatchParen", { fg = p.path, bold = true, underline = true })
	paint("StatusLine StatusLineNC TabLine InclineNormalNC", { fg = p.muted })
	paint("TabLineSel", { fg = p.path, bg = p.selection, bold = true })
	paint("PulseTabEdge", { fg = p.selection })
	paint("PulseTabModified", { fg = p.warm, bg = p.selection })
	paint("TabLineFill", { bg = "NONE" })
	paint("PulsePath", { fg = p.text })
	paint("PulseModified", { fg = p.warm })
	paint("PulseCherryPick", { fg = p.branch })
	paint("PulseChip", { fg = p.chip })
	paint("PulseMuted SnacksPickerDir", { fg = p.muted })
	paint("SnacksIndent", { fg = p.edge })
	paint("SnacksIndentScope", { fg = p.line })
	paint("BlinkCmpGhostText", { fg = p.suggestion })

	paint("Comment @comment", { fg = p.comment })
	paint(
		"Keyword Statement Conditional Repeat Include Boolean @keyword @boolean @constant.builtin @attribute @tag",
		{ fg = p.branch }
	)
	paint(
		"Function @function @function.call @function.method @function.method.call @function.builtin @function.macro",
		{ fg = p.blue }
	)
	paint("Type @type @type.builtin @type.definition @constructor @tag.attribute", { fg = p.path })
	paint("@module @module.builtin", { fg = p.module })
	paint("@variable.builtin @variable.import", { fg = p.secondary })
	paint("@variable.parameter", { fg = p.branch })
	paint("@variable.parameter.builtin", { fg = p.muted, italic = true })
	paint("@property @variable.member", { fg = p.member })
	paint("Constant @constant", { fg = p.warm })
	paint("String Character @string", { fg = p.added })
	paint("@string.documentation", { fg = p.comment, italic = true })
	paint("@string.regexp", { fg = p.path })
	paint("Number Float @number @number.float @string.escape", { fg = p.warm })
	paint("Identifier Operator @variable @operator @punctuation", { fg = p.text })

	-- Keep language-specific GitHub theme overrides in sync with the shared captures.
	paint(
		"@keyword.function @keyword.operator @keyword.exception @keyword.directive @keyword.directive.rust",
		{ link = "@keyword" }
	)
	paint("@variable.member.python @property.lua", { link = "@variable.member" })
	paint("@type.builtin.python", { link = "@type.builtin" })
	paint("@constant.builtin.rust", { link = "@constant.builtin" })
	paint(
		"@module.python @module.rust @module.go @module.c_sharp @module.builtin.lua @module.php @module.elixir",
		{ link = "@module" }
	)
	paint("@function.builtin.lua", { link = "@function.builtin" })
	paint(
		"@variable.builtin.python @variable.builtin.lua @variable.builtin.cpp @variable.builtin.java @variable.builtin.php",
		{ link = "@variable.parameter.builtin" }
	)

	-- LSP tokens inherit the same roles as Tree-sitter, including server-specific names.
	local function tokens(capture, names)
		for name in names:gmatch("%S+") do
			vim.api.nvim_set_hl(0, "@lsp.type." .. name, { link = capture })
		end
	end
	tokens(
		"@type",
		"class interface struct enum type typeParameter typeAlias builtinType trait union selfTypeKeyword constructor"
	)
	tokens("@function", "function method macro")
	tokens("@module", "namespace module package")
	tokens("@keyword", "keyword")
	tokens("@string.regexp", "regexp")
	paint("@lsp.typemod.string.documentation", { link = "@string.documentation" })
	paint("@lsp.typemod.string.escapeSequence", { link = "@string.escape" })
	tokens("@variable.parameter", "parameter")
	tokens("@variable.parameter.builtin", "selfParameter clsParameter selfKeyword")
	tokens("@variable.member", "property field")
	tokens("@attribute", "decorator attribute derive")
	tokens("@constant", "constant const enumMember")
	tokens("@constant.builtin", "builtinConstant")
	paint("@lsp.typemod.variable.readonly @lsp.typemod.property.readonly", { link = "@constant" })
	-- Let syntax distinguish fields from variables and regex patterns from ordinary
	-- Python strings. More specific tokens and modifiers still take precedence.
	paint("@lsp.type.variable @lsp.type.variable.lua @lsp.type.string.python", {})

	for severity, color in pairs({ Error = p.alert, Warn = p.warm, Info = p.blue, Hint = p.branch, Ok = p.added }) do
		for _, kind in ipairs({ "", "Sign", "VirtualText", "VirtualLines", "Floating" }) do
			paint("Diagnostic" .. kind .. severity, { fg = color })
		end
		paint("DiagnosticUnderline" .. severity, { sp = color, undercurl = true })
	end
	paint("ErrorMsg GitSignsDelete Removed diffRemoved", { fg = p.alert })
	paint("WarningMsg GitSignsChange Changed diffChanged", { fg = p.warm })
	paint("GitSignsAdd Added diffAdded", { fg = p.added })
	paint("DiffAdd", { bg = p.plus })
	paint("DiffDelete", { bg = p.minus })
	paint("DiffChange", { bg = p.panel })
	paint("DiffText", { bg = p.selection, bold = true })
end

function M.statusline()
	if vim.g.colors_name ~= "github_dark_default" then
		return "auto"
	end
	local theme = {}
	for mode, accent in pairs({
		normal = p.signal,
		insert = p.added,
		visual = p.branch,
		replace = p.alert,
		command = p.warm,
		terminal = p.path,
		inactive = p.muted,
	}) do
		theme[mode] = {
			a = { fg = accent, bg = "NONE", gui = "bold" },
			b = { fg = p.branch, bg = p.chip },
			c = { fg = p.muted, bg = "NONE" },
			y = { fg = p.muted, bg = "NONE" },
			z = { fg = p.muted, bg = "NONE" },
		}
	end
	return theme
end

return M
