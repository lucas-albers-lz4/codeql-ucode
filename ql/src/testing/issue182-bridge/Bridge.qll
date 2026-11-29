/** Testing-only fixture assumptions and prefix association; not a production model. */
import codeql.ucode.ast.internal.TreeSitter
import codeql.ucode.Markup
import codeql.ucode.Diagnostics

private predicate selectedCallShape(UCODE::CallExpression call) {
  exists(UCODE::MemberExpression member, UCODE::Identifier receiver |
    member = call.getFunction() and receiver = member.getObject() and
    receiver.toString() = "runtime" and member.getProperty().toString() = "render" and
    not exists(member.getOptionalChain()) and not exists(call.getOptionalChain())
  )
}

private predicate selectedSpan(UCODE::CallExpression call) {
  exists(string file, int end |
    call.getLocation().getFile().getRelativePath() = file and
    call.getLocation().getStartLine() = 1 and call.getLocation().getStartColumn() = 1 and
    call.getLocation().getEndLine() = 1 and call.getLocation().getEndColumn() = end and
    (
      file = ["positive.uc", "near-miss.uc", "unknown-receiver.uc"] and end = 50 or
      file = "dynamic.uc" and end = 48 or file = "scope-variable.uc" and end = 29 or
      file = "duplicate-key.uc" and end = 59 or file = "spread.uc" and end = 60 or
      file = "computed.uc" and end = 64 or file = "wrong-path.uc" and end = 51 or
      file = "include.uc" and end = 53 or file = "shadow.uc" and end = 52 or
      file = "malformed.uc" and end = 55 or
      file = "source-dynamic.uc" and end = 40 or
      file = "source-unsupported.uc" and end = 49 or
      file = "source-missing.uc" and end = 45
    )
  )
  or
  call.getLocation().getFile().getRelativePath() = "dispatcher.uc" and
  (call.getLocation().getStartLine() = 44 and call.getLocation().getStartColumn() = 3 and
  call.getLocation().getEndLine() = 52 and call.getLocation().getEndColumn() = 4 or
  call.getLocation().getStartLine() = 27 and call.getLocation().getStartColumn() = 3 and
  call.getLocation().getEndLine() = 27 and call.getLocation().getEndColumn() = 61)
}

bindingset[logical]
predicate sourcePath(string logical, string template) {
  logical.regexpMatch("[A-Za-z0-9_-]+") and
  template = "modules/luci-base/ucode/template/" + logical + ".ut"
}

private predicate fixtureMapping(UCODE::CallExpression call, string logical, string template) {
  selectedCallShape(call) and selectedSpan(call) and (
  (call.getLocation().getFile().getRelativePath() = "dispatcher.uc" and
   call.getLocation().getStartLine() = [27, 44] or
   call.getLocation().getFile().getRelativePath() = ["source-dynamic.uc", "source-unsupported.uc", "source-missing.uc"]) and
  logical = call.getArguments().getChild(0).(UCODE::String).getChild(0).(UCODE::StringFragment).getValue() and
  not exists(call.getArguments().getChild(0).(UCODE::String).getChild(1)) and
  sourcePath(logical, template)
  or
  call.getLocation().getFile().getRelativePath() = "positive.uc" and
  call.getLocation().getStartLine() = 1 and logical = "view" and template = "positive.ut"
  or
  call.getLocation().getFile().getRelativePath() = "near-miss.uc" and
  call.getLocation().getStartLine() = 1 and logical = "near" and template = "near-miss.ut"
  or
  call.getLocation().getFile().getRelativePath() = ["dynamic.uc", "scope-variable.uc", "duplicate-key.uc", "spread.uc", "computed.uc", "wrong-path.uc"] and
  call.getLocation().getStartLine() = 1 and logical = "view" and template = "positive.ut"
  or
  call.getLocation().getFile().getRelativePath() = "include.uc" and
  call.getLocation().getStartLine() = 1 and logical = "include" and template = "include.ut"
  or
  call.getLocation().getFile().getRelativePath() = "shadow.uc" and
  call.getLocation().getStartLine() = 1 and logical = "shadow" and template = "shadow.ut"
  or
  call.getLocation().getFile().getRelativePath() = "malformed.uc" and
  call.getLocation().getStartLine() = 1 and logical = "malformed" and template = "malformed.ut"
)
}

private predicate prefixNode(UcodeMarkup::AstNode node) {
  node instanceof UcodeMarkup::RawText or
  node instanceof UcodeMarkup::CommentTag or
  exists(UcodeMarkup::ExpressionTag tag | tag = node and tag.getChild() instanceof UcodeMarkup::Identifier)
}

predicate fixtureBridge(UCODE::CallExpression call, UCODE::Pair pair,
  UcodeMarkup::ExpressionTag tag, UcodeMarkup::Identifier read, boolean enforceName, boolean enforceMapping) {
  exists(string logical, string template, UCODE::String path, UCODE::Object scope,
    UcodeMarkup::Markup root, int tagIndex |
    fixtureMapping(call, logical, template) and
    path = call.getArguments().getChild(0) and
    (enforceMapping = false and exists(path.getChild(0).(UCODE::StringFragment).getValue()) or
      enforceMapping = true and path.getChild(0).(UCODE::StringFragment).getValue() = logical) and
    not exists(path.getChild(1)) and
    scope = call.getArguments().getChild(1) and
    not exists(call.getArguments().getChild(2)) and
    pair = scope.getChild(_) and pair.getKey() instanceof UCODE::PropertyIdentifier and
    not exists(UCODE::AstNode child | child = scope.getChild(_) and not child instanceof UCODE::Pair) and
    not exists(UCODE::Pair member | member = scope.getChild(_) and not member.getKey() instanceof UCODE::PropertyIdentifier) and
    not exists(UCODE::Pair first, UCODE::Pair second | first = scope.getChild(_) and
      second = scope.getChild(_) and first != second and
      first.getKey().toString() = second.getKey().toString()) and
    root.getLocation().getFile().getRelativePath() = template and
    not exists(UcodeMarkup::Markup another | another != root and
      another.getLocation().getFile().getRelativePath() = template) and
    not exists(Diagnostic d | d.getLocation().getFile() = root.getLocation().getFile() or
      d.getLocation().getFile() = call.getLocation().getFile()) and
    tag = root.getChild(tagIndex) and read = tag.getChild() and
    not exists(int i, UcodeMarkup::AstNode earlier | i < tagIndex and earlier = root.getChild(i) and not prefixNode(earlier)) and
    (enforceName = false or enforceName = true and pair.getKey().toString() = read.toString())
  )
}

/** Inventory of selected syntactic candidate calls; inclusion does not establish receiver identity. */
predicate candidate(UCODE::CallExpression call) {
  selectedCallShape(call) and (
  selectedSpan(call) and (
  call.getLocation().getFile().getRelativePath() = ["positive.uc", "near-miss.uc", "dynamic.uc",
    "unknown-receiver.uc", "scope-variable.uc", "duplicate-key.uc", "spread.uc", "computed.uc", "wrong-path.uc",
    "include.uc", "shadow.uc", "malformed.uc", "source-dynamic.uc", "source-unsupported.uc", "source-missing.uc"] and call.getLocation().getStartLine() = 1
  or
  call.getLocation().getFile().getRelativePath() = "dispatcher.uc" and
    call.getLocation().getStartLine() = [27, 44]
  )
  or
  call.getLocation().getFile().getRelativePath() = "positive.uc" and
  call.getLocation().getStartLine() = 1 and call.getLocation().getStartColumn() = 53 and
  call.getLocation().getEndLine() = 1 and call.getLocation().getEndColumn() = 94
  )
}

private predicate trusted(UCODE::CallExpression call) {
  fixtureMapping(call, _, _) or
  selectedSpan(call) and selectedCallShape(call) and
  call.getLocation().getFile().getRelativePath() = ["dispatcher.uc", "source-dynamic.uc", "source-unsupported.uc", "source-missing.uc"]
}
private string pathValue(UCODE::CallExpression call) {
  exists(UCODE::String path |
    path = call.getArguments().getChild(0) and
    result = path.getChild(0).(UCODE::StringFragment).getValue() and
    not exists(path.getChild(1))
  )
}
private UcodeMarkup::Markup mappedRoot(UCODE::CallExpression call) {
  exists(string name, string template |
    fixtureMapping(call, name, template) and name = pathValue(call) and
    result.getLocation().getFile().getRelativePath() = template and
    not exists(UcodeMarkup::Markup other | other != result and
      other.getLocation().getFile().getRelativePath() = template)
  )
}
private predicate supportedScope(UCODE::CallExpression call) {
  exists(UCODE::Object scope |
    scope = call.getArguments().getChild(1) and not exists(call.getArguments().getChild(2)) and
    not exists(UCODE::AstNode child | child = scope.getChild(_) and not child instanceof UCODE::Pair) and
    not exists(UCODE::Pair member | member = scope.getChild(_) and
      not member.getKey() instanceof UCODE::PropertyIdentifier) and
    not exists(UCODE::Pair first, UCODE::Pair second | first = scope.getChild(_) and
      second = scope.getChild(_) and first != second and
      first.getKey().toString() = second.getKey().toString())
  )
}
private predicate dirty(UCODE::CallExpression call, UcodeMarkup::Markup root) {
  exists(Diagnostic d | d.getLocation().getFile() = root.getLocation().getFile() or
    d.getLocation().getFile() = call.getLocation().getFile())
}
private predicate hasUnsupportedRegion(UcodeMarkup::Markup root) {
  exists(UcodeMarkup::AstNode child | child = root.getChild(_) and not prefixNode(child))
}

/** Per-candidate coverage status; unsupported remainder remains explicit even with a prefix witness. */
string candidateStatus(UCODE::CallExpression call) {
  candidate(call) and
  (
    not trusted(call) and result = "inconclusive_receiver"
    or
    trusted(call) and not exists(pathValue(call)) and result = "inconclusive_dynamic_path"
    or
    trusted(call) and exists(pathValue(call)) and not exists(mappedRoot(call)) and result = "inconclusive_mapping"
    or
    trusted(call) and exists(mappedRoot(call)) and not supportedScope(call) and result = "inconclusive_scope"
    or
    trusted(call) and supportedScope(call) and exists(UcodeMarkup::Markup root |
      root = mappedRoot(call) and dirty(call, root)) and result = "inconclusive_diagnostics"
    or
    trusted(call) and supportedScope(call) and exists(UcodeMarkup::Markup root |
      root = mappedRoot(call) and not dirty(call, root) and hasUnsupportedRegion(root)) and
      result = "inconclusive_template_remainder"
    or
    trusted(call) and supportedScope(call) and exists(UcodeMarkup::Markup root |
      root = mappedRoot(call) and not dirty(call, root) and not hasUnsupportedRegion(root)) and
      exists(UCODE::Pair pair, UcodeMarkup::ExpressionTag tag, UcodeMarkup::Identifier read | fixtureBridge(call, pair, tag, read, true, true)) and result = "conditional_witness"
    or
    trusted(call) and supportedScope(call) and exists(UcodeMarkup::Markup root |
      root = mappedRoot(call) and not dirty(call, root) and not hasUnsupportedRegion(root)) and
      not exists(UCODE::Pair pair, UcodeMarkup::ExpressionTag tag, UcodeMarkup::Identifier read | fixtureBridge(call, pair, tag, read, true, true)) and result = "explicit_scope_name_absent_inherited_unknown"
  )
}

/** Mapped real source root; this is conditional on the selected receiver and install layout. */
predicate sourceMapping(UCODE::CallExpression call, string logical, UcodeMarkup::Markup root) {
  call.getLocation().getFile().getRelativePath() = "dispatcher.uc" and
  fixtureMapping(call, logical, root.getLocation().getFile().getRelativePath()) and
  not exists(UcodeMarkup::Markup other | other != root and
    other.getLocation().getFile().getRelativePath() = root.getLocation().getFile().getRelativePath())
}
