if vim.loader then
	vim.loader.enable()
end

-- _G.dd = function(...)
--     require("util.debug").dump(...)
-- end
-- vim.print = _G.dd

_G.Wudyma = require("wudyma.utils")
require("wudyma.config.options")
require("wudyma.config.keymaps")
require("wudyma.config.autocmds")
require("wudyma.config.commands")
require("wudyma.config.workarounds")
require("wudyma.plugins")
