; extends

; A source path names a module. Its exports can be arbitrary values.
([
  (import_statement source: (string (string_fragment) @module))
  (export_statement source: (string (string_fragment) @module))
  (namespace_import (identifier) @module)
]
  (#set! priority 110))

([
  (import_clause (identifier) @variable.import)
  (import_specifier (identifier) @variable.import)
  (export_statement
    (export_clause (export_specifier (identifier) @variable.import))
    source: (string))
]
  (#lua-match? @variable.import "^[_$]*%l")
  (#set! priority 105))

; Distinguish receivers from globals such as console and window.
([(this) (super)] @variable.parameter.builtin
  (#set! priority 110))

; Keep decorator names distinct from ordinary calls of the same function.
((decorator
  [
    (identifier) @attribute
    (member_expression property: (property_identifier) @attribute)
    (call_expression function: [
      (identifier) @attribute
      (member_expression property: (property_identifier) @attribute)
    ])
  ])
  (#set! priority 130))
