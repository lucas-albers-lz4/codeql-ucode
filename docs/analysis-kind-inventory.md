# Extracted syntax policy inventory

`inventory/AnalysisKindInventory.ql` enumerates named policy memberships of
extracted plain-ucode AST nodes, plus an `unknown` row for each concrete node
outside the 27 concrete named policies. Rows include the CodeQL entity, relative
file path, and full start/end location. Locations alone are not unique AST
identities: distinct nodes can share a span. The BQRS entity preserves identity;
a CSV rendering of its display text and location does not necessarily do so.

The policy is deliberately narrow. `supported` means a cited CFG structure or
choice exists for the named form; it does not assert complete CFG, value flow,
taint, query coverage, or runtime behavior. `transparent` means the named
membership is treated here as a wrapper, structural marker, or a leaf without a value node under the cited rule, not that its descendants are safe. `unknown` includes the template
boundary and every concrete kind not individually named here. A future kind or
unrecognized kind is therefore not silently treated as supported. Results
include stored AST nodes, including partial syntax from files with extraction
errors. Check the routing receipt, `SuccessfullyExtractedFiles`, and
`ExtractionErrors` separately. The inventory does not establish whether a
query's traversal crossed a node or explain a missing path.

| Policy | Named kinds | Basis and limit |
| --- | --- | --- |
| supported | `expression_statement`, `lexical_declaration` | Explicit `EvaluationTree` roots and post-order child selection in `controlflow/internal/ControlFlowGraphImpl.qll`; exclusions apply. This is structural, not an assertion of every execution or value edge. |
| transparent | `declaration`, `primary_expression` | `canonicalNode` excludes corresponding wrapper classes. These names are **schema unions**, not independently extracted kinds (`ucode.dbscheme`); a single concrete node can have one of these memberships as well as another row. |
| transparent | `export_clause`, `export_specifier`, `import_clause`, `named_imports`, `namespace_import` | Module-structure markers are not treated as value-flow nodes by this policy. This does not establish module resolution. |
| transparent | `comment`, `hash_bang_line`, `regex_flags`, `regex_pattern` | Comment, shebang and regex-internal token markers are classified structurally as non-value syntax. This does not assert behavior of the enclosing regex. |
| transparent | `number` | `dataflow/internal/DataFlowPrivate.qll` `valueNode` explicitly documents numbers as lacking a value node. |
| unknown | `arguments`, `computed_property_name`, `else_alt_clause`, `else_clause`, `empty_statement`, `switch_body`, `default`, `unary_expression` | Rules cover some surrounding contexts, but no general classification is inferred: for example, `IfStatementTree` and `IfAltStatementTree` access alternative children directly, while `SwitchStatementTree` accesses switch-body children and the `default` token can also occur in exports. `mayThrow` includes unary expressions but does not alone establish their full semantics. |
| unknown | `optional_chain`, `false`, `null`, `true` | Optional-call and optional-subscript choices do not establish the behavior of every marker, including optional property reads; literal expressions can have value nodes. |
| unknown | `regex`, `template_string`, `template_substitution` | No completeness assertion. `valueNode` documents the regex/template value boundary; substitution handling can depend on context and specialized models. |

The full 29-name policy is a versioned, explicit list in
`AnalysisKindInventory.qll`. A concrete node with only a union membership also
gets an unknown row; the union cannot mask it. A concrete named kind has its
named row and may also have a union row. Unknown concrete kinds use the raw
Tree-sitter wrapper's primary QL class name, not a claim to recover the original
grammar spelling. Nodes without a stored location cannot appear in the table.
Extraction errors and omitted files have no dedicated inventory row; a file
with an error can nevertheless contribute stored syntax rows.

This is an inventory component for a possible later query-specific diagnostic,
not that diagnostic. No production flow or markup behavior is changed. Refs #181.
