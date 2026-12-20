local p = require("wudyma.config.palette")
local M = {}

-- Keep GitHub's plugin support and let the terminal supply the canvas.
-- ColorScheme also fires on a manual switch back from Solarized.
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
	paint("NormalFloat Pmenu", { fg = p.text, bg = p.panel })
	paint("FloatBorder WinSeparator SnacksPickerBorder", { fg = p.edge })
	paint("PulseActiveBorder", { fg = p.line })
	paint("FloatTitle Title Directory", { fg = p.path, bold = true })
	paint("LineNr FoldColumn", { fg = p.gutter })
	paint("NonText Whitespace", { fg = p.edge })
	paint("CursorLine", { bg = p.panel })
	paint("CursorLineNr", { fg = p.path, bold = true })
	paint("PulseFocus", { fg = p.signal, bold = true })
	paint("Cursor lCursor", { fg = p.surface, bg = p.signal })
	paint("Visual PmenuSel SnacksPickerListCursorLine", { bg = p.selection })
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
	paint("BlinkCmpGhostText CopilotSuggestion", { fg = p.suggestion })

	paint("Comment @comment", { fg = p.comment })
	paint(
		"Keyword Statement Conditional Repeat Include Boolean Constant @keyword @boolean @constant @tag",
		{ fg = p.branch }
	)
	paint("Function @function @function.call @function.method @function.method.call @function.builtin", { fg = p.blue })
	paint("Type @type @type.builtin @variable.parameter @tag.attribute", { fg = p.path })
	paint("String Character @string", { fg = p.added })
	paint("Number Float @number @number.float @string.escape", { fg = p.warm })
	paint("Identifier Operator @variable @operator @punctuation @property @variable.member", { fg = p.text })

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
