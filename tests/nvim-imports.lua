-- Exercise each query extension with installed parsers only. No plugin startup or downloads.
local root = vim.fn.stdpath("config") .. "/after/queries/"
local function check(lang, source, expected)
	if not vim.treesitter.language.add(lang) then
		return
	end
	local queries = {}
	local function extend(name)
		local path = root .. name .. "/highlights.scm"
		local lines = vim.fn.readfile(path)
		assert(lines[1] == "; extends", path)
		table.insert(queries, table.concat(lines, "\n"))
	end
	if lang == "javascript" or lang == "typescript" or lang == "tsx" then
		extend("ecma")
		if lang ~= "javascript" then
			extend("typescript")
		end
	else
		extend(lang)
	end
	local query = vim.treesitter.query.parse(lang, table.concat(queries, "\n"))
	local tree = vim.treesitter.get_string_parser(source, lang):parse()[1]
	assert(not tree:root():has_error(), lang)
	local actual = {}
	for id, node in query:iter_captures(tree:root(), source) do
		actual[vim.treesitter.get_node_text(node, source)] = query.captures[id]
	end
	for word, group in pairs(expected) do
		assert((actual[word] or false) == group, lang .. " " .. word .. " " .. vim.inspect(actual))
	end
end

check("python", "from .lib import util as helper, Model, MAX_SIZE\nvalue = item", {
	util = "variable.import",
	helper = "variable.import",
	Model = false,
	MAX_SIZE = false,
	item = false,
})
check("javascript", "import fs, { read as load } from 'pkg'; const x = 'plain'", {
	fs = "variable.import",
	read = "variable.import",
	load = "variable.import",
	pkg = "module",
	plain = false,
})
for _, lang in ipairs({ "typescript", "tsx" }) do
	check(lang, "import type { shape as form } from 'types'; import * as net from 'lib'", {
		shape = "type",
		form = "type",
		net = "module",
		lib = "module",
	})
end
check("lua", "local lib = require('pkg')\nlocal f = require('pkg').method\nlocal x = other('plain')", {
	lib = "module",
	pkg = "module",
	f = false,
	method = false,
	x = false,
	plain = false,
})
check("go", 'package demo\nimport "encoding/json"\n', { ["encoding/json"] = "module" })
check("java", "import java.util.List; import static java.lang.Math.abs; class Foo {}", {
	java = "module",
	util = "module",
	List = false,
	abs = "variable.import",
	Foo = false,
})
check("rust", "use std::fmt as format; use crate::types::{Data, parse};", {
	fmt = "variable.import",
	format = "variable.import",
	crate = "module",
	Data = false,
	parse = "variable.import",
})
