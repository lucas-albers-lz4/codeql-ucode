/** Bounded database inventory policy; this does not model flow or prove coverage. */
import codeql.ucode.ast.internal.TreeSitter

/** Named policy memberships. The declaration and primary-expression names are schema unions. */
predicate namedAnalysisKind(UCODE::AstNode n, string kind, string status) {
  n instanceof UCODE::Declaration and kind = "declaration" and status = "transparent"
  or
  n instanceof UCODE::PrimaryExpression and kind = "primary_expression" and status = "transparent"
  or
  n instanceof UCODE::Arguments and kind = "arguments" and status = "unknown"
  or
  n instanceof UCODE::ComputedPropertyName and kind = "computed_property_name" and status = "unknown"
  or
  n instanceof UCODE::ElseAltClause and kind = "else_alt_clause" and status = "unknown"
  or
  n instanceof UCODE::ElseClause and kind = "else_clause" and status = "unknown"
  or
  n instanceof UCODE::EmptyStatement and kind = "empty_statement" and status = "unknown"
  or
  n instanceof UCODE::ExportClause and kind = "export_clause" and status = "transparent"
  or
  n instanceof UCODE::ExportSpecifier and kind = "export_specifier" and status = "transparent"
  or
  n instanceof UCODE::ExpressionStatement and kind = "expression_statement" and status = "supported"
  or
  n instanceof UCODE::ImportClause and kind = "import_clause" and status = "transparent"
  or
  n instanceof UCODE::LexicalDeclaration and kind = "lexical_declaration" and status = "supported"
  or
  n instanceof UCODE::NamedImports and kind = "named_imports" and status = "transparent"
  or
  n instanceof UCODE::NamespaceImport and kind = "namespace_import" and status = "transparent"
  or
  n instanceof UCODE::Regex and kind = "regex" and status = "unknown"
  or
  n instanceof UCODE::SwitchBody and kind = "switch_body" and status = "unknown"
  or
  n instanceof UCODE::TemplateString and kind = "template_string" and status = "unknown"
  or
  n instanceof UCODE::TemplateSubstitution and kind = "template_substitution" and status = "unknown"
  or
  n instanceof UCODE::UnaryExpression and kind = "unary_expression" and status = "unknown"
  or
  n instanceof UCODE::Comment and kind = "comment" and status = "transparent"
  or
  n instanceof UCODE::Default and kind = "default" and status = "unknown"
  or
  n instanceof UCODE::False and kind = "false" and status = "unknown"
  or
  n instanceof UCODE::HashBangLine and kind = "hash_bang_line" and status = "transparent"
  or
  n instanceof UCODE::Null and kind = "null" and status = "unknown"
  or
  n instanceof UCODE::Number and kind = "number" and status = "transparent"
  or
  n instanceof UCODE::OptionalChain and kind = "optional_chain" and status = "unknown"
  or
  n instanceof UCODE::RegexFlags and kind = "regex_flags" and status = "transparent"
  or
  n instanceof UCODE::RegexPattern and kind = "regex_pattern" and status = "transparent"
  or
  n instanceof UCODE::True and kind = "true" and status = "unknown"
}

/** A concrete named policy, excluding the two union memberships. */
predicate concreteAnalysisKind(UCODE::AstNode n) {
  exists(string kind, string status |
    namedAnalysisKind(n, kind, status) and not kind = ["declaration", "primary_expression"]
  )
}
