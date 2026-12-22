; extends

; Leave class names and static members to the type and constant captures.
((scoped_identifier (identifier) @module)
  (#has-ancestor? @module import_declaration package_declaration)
  (#lua-match? @module "^%l")
  (#set! priority 105))

((import_declaration "static" (scoped_identifier name: (identifier) @variable.import) .)
  (#lua-match? @variable.import "^%l")
  (#set! priority 110))
