-- Run from test_configs.py against a rendered configuration, without plugins.

local pulse = require("wudyma.config.pulse")
local p = require("wudyma.config.palette")
-- Reproduce the upstream class link and a filetype-specific fallback on theme reload.
vim.api.nvim_set_hl(0, "@lsp.type.class", { link = "@function" })
vim.api.nvim_set_hl(0, "@variable.member.python", { fg = p.text })
vim.api.nvim_set_hl(0, "NormalFloat", { bg = p.panel })
vim.api.nvim_set_hl(0, "BlinkCmpMenu", { bg = p.panel })
pulse.apply()
local function color(group, key)
	return string.format("#%06X", vim.api.nvim_get_hl(0, { name = group, link = false })[key])
end
for group, expected in pairs({
	["@lsp.type.class"] = p.path,
	["@lsp.type.interface"] = p.path,
	["@lsp.type.struct"] = p.path,
	["@lsp.type.typeParameter"] = p.path,
	["@lsp.type.method"] = p.blue,
	["@lsp.type.function"] = p.blue,
	["@lsp.type.parameter"] = p.branch,
	["@lsp.type.decorator"] = p.branch,
	["@lsp.type.namespace"] = p.module,
	["@lsp.type.module"] = p.module,
	["@module.python"] = p.module,
	["@module.builtin.lua"] = p.module,
	["@variable.import"] = p.secondary,
	["@keyword.function"] = p.branch,
	["@keyword.operator"] = p.branch,
	["@keyword.exception"] = p.branch,
	["@constructor"] = p.path,
	["@string"] = p.added,
	["@string.regexp"] = p.path,
	["@lsp.type.regexp"] = p.path,
	["@lsp.typemod.string.documentation"] = p.comment,
	["@lsp.typemod.string.escapeSequence"] = p.warm,
	["@lsp.type.property"] = p.member,
	["@lsp.type.enumMember"] = p.warm,
	["@lsp.typemod.variable.readonly"] = p.warm,
	["@lsp.typemod.property.readonly"] = p.warm,
	["@variable.member.python"] = p.member,
	["@property.lua"] = p.member,
	["@type.builtin.python"] = p.path,
	["@variable"] = p.text,
	["@variable.parameter"] = p.branch,
	["@variable.builtin"] = p.secondary,
}) do
	assert(color(group, "fg") == expected, group)
end
for _, group in ipairs({
	"@lsp.type.selfParameter",
	"@lsp.type.clsParameter",
	"@lsp.type.selfKeyword",
	"@variable.builtin.python",
}) do
	assert(color(group, "fg") == p.muted, group)
	assert(vim.api.nvim_get_hl(0, { name = group, link = false }).italic, group)
end
-- ty sometimes returns a generic variable token for a field.
assert(not vim.api.nvim_get_hl(0, { name = "@lsp.type.variable", link = false }).fg)
assert(not vim.api.nvim_get_hl(0, { name = "@lsp.type.string.python", link = false }).fg)
assert(vim.api.nvim_get_hl(0, { name = "@lsp.typemod.string.documentation", link = false }).italic)
assert(p.module ~= p.secondary and p.module ~= p.member and p.module ~= p.text)
assert(color("DiagnosticVirtualTextError", "fg") == p.alert)
assert(color("Visual", "bg") == p.selection)
for _, group in ipairs({
	"Normal",
	"NormalFloat",
	"FloatBorder",
	"Pmenu",
	"BlinkCmpMenu",
	"BlinkCmpDoc",
	"BlinkCmpSignatureHelp",
	"TinyCmdlineNormal",
	"SnacksPickerInputCursorLine",
	"SnacksPickerBoxBorder",
	"SnacksPickerPreviewBorder",
}) do
	assert(not vim.api.nvim_get_hl(0, { name = group, link = false }).bg, group)
end
for _, group in ipairs({
	"PulseSelection",
	"PmenuSel",
	"BlinkCmpMenuSelection",
	"SnacksPickerListCursorLine",
	"SnacksPickerPreviewCursorLine",
}) do
	assert(color(group, "bg") == p.selection, group)
end
assert(color("TinyCmdlineTitle", "fg") == p.path)
assert(color("TinyCmdlineBorder", "fg") == p.line)
assert(color("BlinkCmpMenuBorder", "fg") == p.line)
assert(color("BlinkCmpDocBorder", "fg") == p.edge)
assert(color("SnacksNotifierBorderWarn", "fg") == p.edge)
for _, preview in ipairs({ false, true, false }) do
	pulse.focus_preview(preview)
	assert(color("SnacksPickerBoxBorder", "fg") == (preview and p.edge or p.line))
	assert(color("SnacksPickerPreviewBorder", "fg") == (preview and p.line or p.edge))
	assert(color("FloatBorder", "fg") == p.edge)
end
assert(color("@function.call", "fg") == p.blue)
assert(color("CursorLineNr", "fg") == p.path)
assert(color("DiffAdd", "bg") == p.plus)
assert(color("DiffDelete", "bg") == p.minus)
assert(color("Search", "fg") == p.path)
assert(color("CurSearch", "bg") == p.signal)
assert(vim.g.terminal_color_4 == "#58A6FF")
vim.g.colors_name = "github_dark_default"
local modes = pulse.statusline()
assert(modes.normal.a.fg == p.signal and modes.insert.a.fg == p.added)
assert(modes.visual.a.fg == p.branch and modes.replace.a.fg == p.alert)
for _, mode in pairs(modes) do
	assert(mode.a.bg == "NONE" and mode.c.bg == "NONE" and mode.y.bg == "NONE" and mode.z.bg == "NONE")
	assert(mode.b.fg == p.branch and mode.b.bg == p.chip)
end
for _, group in ipairs({ "StatusLine", "StatusLineNC", "InclineNormalNC", "TabLine", "TabLineFill", "PulseTabEdge" }) do
	assert(not vim.api.nvim_get_hl(0, { name = group }).bg, group)
end
assert(color("PulseTabEdge", "fg") == color("TabLineSel", "bg"))
assert(color("PulseTabModified", "bg") == color("TabLineSel", "bg"))
assert(color("PulseTabModified", "fg") == p.warm)
assert(color("PulseActiveBorder", "fg") == p.line)
assert(color("PulseCherryPick", "fg") == p.branch)
assert(color("PulseChip", "fg") == p.chip)
local tabs = require("wudyma.utils.tabline")
assert(tabs.shorten("中文文件名", 7) == "中文文…")
assert(tabs.shorten("中文文件名", 7, true) == "…文件名")
assert(tabs.filename("account-recovery-form.test.ts", 11) == "acc…test.ts")
local lualine = require("wudyma.utils.lualine")
local path = lualine.pretty_path({
	readonly_icon = " [ro]",
	modified_sign = " ●",
	directory_hl = "PulseMuted",
	filename_hl = "PulsePath",
})
local function status()
	return vim.api.nvim_eval_statusline(path(), {}).str
end
local function bar()
	return vim.api.nvim_eval_statusline(tabs.render(), { use_tabline = true }).str
end
vim.o.showtabline = 1
vim.o.tabline = "%!v:lua.require('wudyma.utils.tabline').render()"
vim.o.columns = 118
assert(lualine.branch("") == "")
assert(lualine.branch("fix/100%%中文") == "fix/100%%中文")
assert(lualine.branch("feature/1234567890abcdef") == "feature/1234567890…")
vim.o.columns = 72
assert(lualine.branch("fix/100%%中文测试") == "fix/100%%中…")
vim.o.columns = 118
vim.api.nvim_buf_set_name(0, "src/100%测试.lua")
assert(status() == "src" .. package.config:sub(1, 1) .. "100%测试.lua", status())
local layout = lualine.layout()
local ns = vim.api.nvim_create_namespace("pulse-test")
local diagnostics = {}
for severity = 1, 4 do
	table.insert(diagnostics, { lnum = 0, col = 0, severity = severity, message = "test" })
end
vim.diagnostic.set(ns, 0, diagnostics)
vim.b.gitsigns_status_dict = { added = 24, changed = 12, removed = 11 }
vim.o.columns = 36
assert(layout.mode("NORMAL") == "◇ N")
assert(layout.diagnostics().error == 1 and layout.diagnostics().hint == nil)
local narrow = lualine.pretty_path({ width = layout.path_width })
assert(vim.api.nvim_eval_statusline(narrow(), {}).str == "100%测试.lua")
assert(not layout.diff() and not layout.progress())
vim.o.columns = 72
assert(layout.mode("NORMAL") == "◇ NORMAL")
layout.branch("feature/account-recovery")
assert(layout.path_width(2) >= 12 and not layout.diff())
vim.o.columns = 118
layout.mode("NORMAL")
assert(layout.branch("main") == "main")
layout.path_width(2)
assert(layout.diagnostics().hint == 1 and layout.diff().modified == 12 and layout.progress())
vim.diagnostic.reset(ns, 0)
vim.b.gitsigns_status_dict = nil
vim.cmd.tabnew()
vim.api.nvim_buf_set_name(0, "lib/auth.ts")
assert(status() == "lib" .. package.config:sub(1, 1), status())
assert(bar():find("100%测试.lua", 1, true))
assert(bar():find("auth.ts", 1, true), bar())
vim.bo.modified = true
assert(bar():find("auth.ts ●", 1, true), bar())
vim.cmd.tabfirst()
assert(bar():find(" 100%测试.lua", 1, true) == 1, bar())
vim.cmd.tablast()
vim.bo.readonly = true
assert(status() == "lib" .. package.config:sub(1, 1) .. " [ro]", status())
vim.o.columns = 51
assert(status() == " [ro]", status())
vim.cmd.vnew()
vim.api.nvim_buf_set_name(0, "新文件.lua")
assert(bar():find("新文件.lua", 1, true), bar())
vim.cmd.wincmd("p")
assert(bar():find("auth.ts", 1, true), bar())
vim.o.showtabline = 0
assert(status() == "auth.ts ● [ro]", status())
vim.o.showtabline = 1
for i = 1, 10 do
	vim.cmd.tabnew()
	vim.api.nvim_buf_set_name(0, "测试长文件名字数据处理模块" .. i .. ".ts")
end
vim.cmd("tabnext 2")
for _, cols in ipairs({ 36, 48, 72, 100, 128 }) do
	vim.o.columns = cols
	local actual = bar()
	assert(actual:find("auth.ts ●", 1, true), actual)
	assert(select(2, actual:gsub("", "")) == 1 and select(2, actual:gsub("", "")) == 1)
	assert(vim.fn.strwidth(actual) <= cols, actual)
end
assert(bar():find("模块1.ts", 1, true) and bar():find("模块2.ts", 1, true))
assert(bar():find("›", 1, true))
vim.cmd("tablast")
assert(bar():find("模块10.ts", 1, true) and bar():find("‹", 1, true))

vim.o.columns = 128
for _, name in ipairs({ "src/auth/index.ts", "src/profile/index.ts", "lib/profile/index.ts" }) do
	vim.cmd.tabnew()
	vim.api.nvim_buf_set_name(0, name)
end
local function labels()
	return (bar():gsub("\\", "/"))
end
assert(labels():find("auth/index.ts", 1, true) and not labels():find("src/auth/index.ts", 1, true))
assert(labels():find("src/profile/index.ts", 1, true))
assert(labels():find("lib/profile/index.ts", 1, true))
vim.cmd.tabclose()
assert(labels():find("profile/index.ts", 1, true))
vim.cmd.tabclose()
assert(labels():find("index.ts", 1, true))
