; extends

; Type-only imports include lowercase type aliases.
([
  (import_statement "type" (import_clause
    (named_imports (import_specifier (identifier) @type))))
  (import_specifier "type" (identifier) @type)
]
  (#set! priority 110))
