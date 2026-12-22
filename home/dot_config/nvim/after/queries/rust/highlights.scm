; extends

; A use alias may denote a module, function, type or constant.
([
  (use_declaration argument: (scoped_identifier name: (identifier) @variable.import))
  (use_as_clause path: (identifier) @variable.import)
  (use_as_clause path: (scoped_identifier name: (identifier) @variable.import))
  (use_as_clause alias: (identifier) @variable.import)
  (use_list (identifier) @variable.import)
]
  (#lua-match? @variable.import "^_*%l")
  (#set! priority 105))

([(crate) (super)] @module
  (#has-ancestor? @module use_declaration)
  (#set! priority 110))

; rust-analyzer uses selfKeyword for both a receiver and a module path.
((self) @variable.parameter.builtin
  (#set! priority 110))

((self) @module
  (#has-parent? @module use_list scoped_use_list scoped_identifier scoped_type_identifier visibility_modifier)
  (#set! priority 130))
