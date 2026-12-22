; extends

((function_call
  name: (identifier) @_require
  arguments: (arguments (string content: (string_content) @module)))
  (#eq? @_require "require")
  (#set! priority 110))

; Only a direct, single binding. require("lib").method is a member lookup.
((variable_declaration
  (assignment_statement
    (variable_list . (identifier) @module .)
    (expression_list . (function_call name: (identifier) @_require) .)))
  (#eq? @_require "require")
  (#set! priority 110))
