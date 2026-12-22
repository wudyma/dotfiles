; extends

; The part after "import" can be any exported value. Keep syntax-inferred
; classes and constants, and let ty refine other names and aliases.
((import_from_statement
  name: [
    (dotted_name (identifier) @variable.import)
    (aliased_import name: (dotted_name (identifier) @variable.import))
    (aliased_import alias: (identifier) @variable.import)
  ])
  (#lua-match? @variable.import "^_*%l")
  (#set! priority 105))

; ty can report the callable as a method. Color only its name, never its arguments.
((decorator
  [
    (identifier) @attribute
    (attribute attribute: (identifier) @attribute)
    (call function: [
      (identifier) @attribute
      (attribute attribute: (identifier) @attribute)
    ])
  ])
  (#set! priority 130))
