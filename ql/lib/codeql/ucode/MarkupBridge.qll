/**
 * Issue #182 Phase 1 — markup production-dataflow bridge (bounded, syntactic).
 *
 * This is a labeled, explicit construct, NOT a generic dataflow edge. Template
 * STRING nodes have no dataflow value node (`DataFlowPrivate.qll` `valueNode`),
 * and the shipped `TemplateNoValueFlow.ql` test requires an empty
 * substitution->template `localFlowStep` result. Nothing here adds a
 * value-preserving `localFlowStep` across the interpolation boundary.
 *
 * Design (binding):
 *  D1 taint attaches to TOP-LEVEL SCOPE NAMES passed to a render call
 *     (`loadfile(path,{raw_mode:false})` bound to a name, called with one scope
 *     object). Ordinary `.field` access flows within the template expression.
 *  D2 sanitizers are arg-sensitive luci `ucode-mod-html` identities:
 *     `entityencode(x,true)` attribute-safe barrier; bare `entityencode(x)`
 *     encodes only `< & >` (NOT quote-safe, partial); `striptags` not a barrier.
 *     Nested chains (`entityencode(striptags(x))`) unwrap recursively to the
 *     root identifier; the strength label is the OUTERMOST call's D2 strength
 *     (it is applied last). This can understate protection (conservative: the
 *     sink stays attributed) but never overstates it for the outermost shape.
 *  D3 every substitution (`{{ }}`) is a sink (one raw output form).
 *  D4 `{% include(path,{...}) %}` is a same-named-identifier scope join.
 *     Dynamic/computed render or include paths are `inconclusive`, never guessed.
 *
 * Taint and binding reuse the bounded syntactic models in `m3/Models.qll`
 * (`RequestArgsAccess`, `locallyTainted`, `taintedBinding`, `sameRpcMethod`).
 * Not production taint, not `path_found`.
 */

import codeql.ucode.ast.internal.TreeSitter
import codeql.ucode.m3.Models

/** Exactly `n` arguments on a call (TreeSitter has no getNumberOfArguments). */
private predicate argCount(UCODE::CallExpression c, int n) {
  count(int i | exists(c.getArguments().getChild(i))) = n
}

/**
 * A `loadfile(path, { raw_mode: false })` template-load call (D1). Builtin
 * `loadfile`: a same-file declaration shadowing the name makes it unknown.
 */
class TemplateLoadCall extends NamedCall {
  TemplateLoadCall() {
    this.getName() = "loadfile" and
    argCount(this, 2) and
    exists(UCODE::Object opts, UCODE::Pair p |
      opts = this.getArgument(1) and
      p = opts.getChild(_) and
      propertyName(p.getKey()) = "raw_mode" and
      p.getValue() instanceof UCODE::False
    ) and
    not exists(UCODE::VariableDeclarator d |
      d.getName().getValue() = "loadfile" and
      d.getLocation().getFile() = this.getLocation().getFile()
    )
  }

  /** The path argument (argument 0). */
  UCODE::AstNode getPathArgument() { result = this.getArgument(0) }
}

/**
 * Same-file D1 render shape (unchanged from #182): `call` invokes a template
 * bound from `load` with exactly one scope object argument. Association is
 * same-file binding of the load result to the called name; not CFG/SSA.
 */
private predicate renderCallSameFile(NamedCall call, TemplateLoadCall load, UCODE::Object scope) {
  argCount(call, 1) and
  scope = call.getArgument(0) and
  exists(UCODE::VariableDeclarator d |
    d.getValue() = load and
    d.getName().getValue() = call.getName() and
    d.getLocation().getFile() = call.getLocation().getFile()
  )
}

/**
 * R2 (issue #194): the luci runtime `render_ucode` method body — the
 * `render_ucode: function(path, scope) { ... }` pair-value whose body holds a
 * `loadfile` on its first formal parameter. Verified at
 * luci@b2e0be4b modules/luci-base/ucode/runtime.uc:74-81 (loadfile at :75).
 * Identified structurally (not by file name); the enumerated real shape.
 */
private UCODE::FunctionExpression renderUcodeFn() {
  exists(UCODE::Pair m |
    propertyName(m.getKey()) = "render_ucode" and
    result = m.getValue() and
    exists(TemplateLoadCall load |
      load.getParent*() = result.getBody() and
      load.getPathArgument().(UCODE::Identifier).getValue() =
        result.getParameters().getChild(0).(UCODE::Identifier).getValue()
    )
  )
}

/** R2: the `loadfile(path, {raw_mode:false})` inside `render_ucode` (runtime.uc:75). */
private TemplateLoadCall renderUcodeLoad() {
  exists(UCODE::FunctionExpression fn |
    fn = renderUcodeFn() and
    result.getParent*() = fn.getBody() and
    result.getPathArgument().(UCODE::Identifier).getValue() =
      fn.getParameters().getChild(0).(UCODE::Identifier).getValue()
  )
}

/**
 * R2 shape A: cross-file method dispatch `runtime.render(<path>, <scope>)` — the
 * dispatcher.uc entry sites (e.g. :953/:960 at the pin). Bounded syntactic shape:
 * member callee `runtime.render`, exactly two arguments. This is the enumerated
 * entry to the runtime render chain; it is NOT generic call-graph inference.
 */
private predicate runtimeRenderEntry(
  UCODE::CallExpression entry, UCODE::AstNode pathActual, UCODE::AstNode scopeActual
) {
  exists(UCODE::MemberExpression callee |
    callee = entry.getFunction() and
    callee.getObject().(UCODE::Identifier).getValue() = "runtime" and
    callee.getProperty().getValue() = "render" and
    argCount(entry, 2) and
    pathActual = entry.getArguments().getChild(0) and
    scopeActual = entry.getArguments().getChild(1)
  )
}

/**
 * R2: the entry actuals reaching `render_ucode`'s formals through the enumerated
 * runtime chain `render -> render_any -> render_ucode`
 * (runtime.uc:139->141->118->127->74 at the pin). Modeled call-site-insensitively:
 * `render_ucode`'s `path`/`scope` formals bind to the actuals of the enumerated
 * `runtime.render` entry shape. Per-invocation pairing is out of scope (no generic
 * call-graph). `render_any` wraps the path as `${template_directory}/${path}.ut`
 * (the R1 install rule) and the scope as `proto(scope ?? {}, ...)`; top-level
 * scope names (D1) pass through both unchanged.
 */
private predicate dispatchActuals(UCODE::AstNode pathActual, UCODE::AstNode scopeActual) {
  runtimeRenderEntry(_, pathActual, scopeActual)
}

/** Unwrap `X ?? {}` coalesce to `X` (the scope object with optional fallback). */
private UCODE::AstNode unwrapCoalesce(UCODE::AstNode n) {
  result = n
  or
  exists(UCODE::BinaryExpression b |
    b = n and b.getOperator() = "??" and b.getRight() instanceof UCODE::Object |
    result = unwrapCoalesce(b.getLeft())
  )
}

/**
 * R2 shape B: the 3/4-arg render-execution wrappers INSIDE `render_ucode`:
 * `call(tmplfunc, null, scope ?? {})` (runtime.uc:80) and
 * `render(call, tmplfunc, null, scope ?? {})` (runtime.uc:78). `tmplfunc` is the
 * load-bound name; the scope argument is `render_ucode`'s scope formal, optionally
 * coalesced `?? {}`. The associated load is the same-file `render_ucode` loadfile.
 */
private predicate wrapperCall(UCODE::CallExpression call, TemplateLoadCall load) {
  load = renderUcodeLoad() and
  call.getParent*() = renderUcodeFn().getBody() and
  exists(UCODE::Identifier tmplfunc, UCODE::AstNode scopeArg |
    (
      call.getFunction().(UCODE::Identifier).getValue() = "call" and
      argCount(call, 3) and
      tmplfunc = call.getArguments().getChild(0) and
      call.getArguments().getChild(1) instanceof UCODE::Null and
      scopeArg = call.getArguments().getChild(2)
      or
      call.getFunction().(UCODE::Identifier).getValue() = "render" and
      argCount(call, 4) and
      call.getArguments().getChild(0).(UCODE::Identifier).getValue() = "call" and
      tmplfunc = call.getArguments().getChild(1) and
      call.getArguments().getChild(2) instanceof UCODE::Null and
      scopeArg = call.getArguments().getChild(3)
    ) and
    exists(UCODE::VariableDeclarator d |
      d.getValue() = load and
      d.getName().getValue() = tmplfunc.getValue() and
      d.getLocation().getFile() = call.getLocation().getFile()
    ) and
    unwrapCoalesce(scopeArg).(UCODE::Identifier).getValue() =
      renderUcodeFn().getParameters().getChild(1).(UCODE::Identifier).getValue()
  )
}

/**
 * Holds if `a` and `b` sit in the same *nearest* enclosing function (issue #196
 * gate findings 2+6). Uses the innermost function node containing each argument,
 * NOT a shared function ancestor: two sibling callbacks nested under one RPC
 * method have different nearest functions and therefore never join, so a scope
 * object bound in one callback cannot be associated with a render call made in
 * another. This is deliberately stricter than `sameRpcMethod` (which shares one
 * method node across sibling callbacks); this bridge predicate must not admit
 * that. Two nodes with no enclosing function in the same file compare equal.
 */
private predicate isFunctionLike(UCODE::AstNode f) {
  f instanceof UCODE::FunctionExpression or f instanceof UCODE::ArrowFunction
}

/** The innermost function node strictly containing `n`, if any. */
private UCODE::AstNode nearestEnclosingFunction(UCODE::AstNode n) {
  result = n.getParent*() and
  isFunctionLike(result) and
  not exists(UCODE::AstNode inner |
    inner = n.getParent+() and inner.getParent+() = result and isFunctionLike(inner)
  )
}

private predicate sameEnclosingFunction(UCODE::AstNode a, UCODE::AstNode b) {
  exists(UCODE::AstNode f | nearestEnclosingFunction(a) = f and nearestEnclosingFunction(b) = f)
  or
  (
    not exists(nearestEnclosingFunction(a)) and
    not exists(nearestEnclosingFunction(b)) and
    a.getLocation().getFile() = b.getLocation().getFile()
  )
}

/**
 * Resolve a render scope argument to its object: an object literal directly, or
 * an identifier bound same-file to an object (declarator or assignment). The
 * dispatcher.uc sysauth scope is `let scope = { duser:'root', fuser:user }`
 * (:948) passed by identifier at :953/:960.
 *
 * Gate findings 2+6 (#196): the identifier binding and the use must be inside
 * the SAME nearest enclosing function, so neither a same-named scope object in
 * a different function nor sibling callbacks nested under one RPC method can
 * join. Delegates NO shared-ancestor semantics: `sameRpcMethod` (one method
 * node, possibly via different nested callbacks) is intentionally NOT used
 * here because it admits sibling callbacks.
 */
private UCODE::Object scopeObject(UCODE::AstNode arg) {
  result = arg
  or
  exists(UCODE::Identifier id |
    id = arg and
    (
      exists(UCODE::VariableDeclarator d |
        d.getName().getValue() = id.getValue() and
        d.getValue() = result and
        d.getLocation().getFile() = id.getLocation().getFile() and
        sameEnclosingFunction(id, d)
      )
      or
      exists(UCODE::AssignmentExpression a |
        a.getLeft().(UCODE::Identifier).getValue() = id.getValue() and
        a.getRight() = result and
        a.getLocation().getFile() = id.getLocation().getFile() and
        sameEnclosingFunction(id, a)
      )
    )
  )
}

/**
 * Holds if `call` is an admitted render call (D1) invoking the template bound
 * from `load` with scope object `scope`. Three enumerated shapes: the unchanged
 * same-file single-scope-object call; R2 cross-file `runtime.render(path, scope)`;
 * R2 `call/render(tmplfunc, null, scope ?? {})` wrappers inside `render_ucode`.
 * The call type is widened from `NamedCall` to `UCODE::CallExpression` to admit
 * the member-callee dispatch shape; all #182 same-file rows are preserved.
 */
predicate renderCall(UCODE::CallExpression call, TemplateLoadCall load, UCODE::Object scope) {
  renderCallSameFile(call, load, scope)
  or
  exists(UCODE::AstNode scopeActual |
    runtimeRenderEntry(call, _, scopeActual) and
    load = renderUcodeLoad() and
    scope = scopeObject(scopeActual)
  )
  or
  exists(UCODE::AstNode scopeActual |
    wrapperCall(call, load) and
    dispatchActuals(_, scopeActual) and
    scope = scopeObject(scopeActual)
  )
}

/**
 * The path argument AND scope object for an admitted render call, correlated per
 * entry so a template root is never paired with a scope from a DIFFERENT entry.
 * Same-file shape: the load's own path argument + the call's scope object. R2
 * shape A: the entry call's path actual + scope actual (one entry). R2 shape B:
 * the wrapper bound to a SINGLE `runtime.render` entry — path and scope come from
 * the SAME `dispatchActuals` tuple (call-site-insensitive across entries, but
 * never cross-producting one entry's path with another entry's scope; D4: no
 * guessed associations). The load's raw path argument is `render_ucode`'s `path`
 * formal, dynamic on its own; the entry path actual is what resolves (R1).
 */
private predicate renderPathScope(
  UCODE::CallExpression call, TemplateLoadCall load, UCODE::AstNode pathArg, UCODE::Object scope
) {
  renderCallSameFile(call, load, scope) and pathArg = load.getPathArgument()
  or
  exists(UCODE::AstNode scopeActual |
    runtimeRenderEntry(call, pathArg, scopeActual) and
    load = renderUcodeLoad() and
    scope = scopeObject(scopeActual)
  )
  or
  exists(UCODE::AstNode scopeActual |
    wrapperCall(call, load) and
    dispatchActuals(pathArg, scopeActual) and
    scope = scopeObject(scopeActual)
  )
}

/**
 * Syntactic literal value of a `.uc` template-path argument: quoted string,
 * literal-only template string, or `+` concatenation of those. A template
 * substitution or any other expression yields no result (dynamic =>
 * inconclusive).
 */
private string pathLiteral(UCODE::AstNode n) {
  result = stringLiteralValue(n.(UCODE::String))
  or
  exists(UCODE::TemplateString ts |
    ts = n and
    not exists(UCODE::TemplateSubstitution sub | sub = ts.getChild(_))
  |
    result =
      strictconcat(int i, UCODE::StringFragment frag | frag = ts.getChild(i) |
        frag.getValue() order by i
      )
  )
  or
  exists(UCODE::BinaryExpression b | b = n and b.getOperator() = "+" |
    result = pathLiteral(b.getLeft()) + pathLiteral(b.getRight())
  )
}

/**
 * Escape the CodeQL LIKE metacharacters in a literal path segment before it is
 * interpolated into a `matches` pattern (issue #196 gate finding 1). In CodeQL
 * `string.matches`, `%` matches any sequence and `_` any single character; a
 * literal template path containing them (e.g. `w%ld_head`) would otherwise act
 * as a wildcard and resolve unrelated sibling roots.
 *
 * CodeQL `matches` has NO bracket character-class support: `[%]` is the three
 * literal characters `[`, `%`, `]`, not a class (verified empirically —
 * `"a%b".matches("a[%]b")` is false). The correct escape is a backslash prefix:
 * `\%`, `\_`, and `\\` for a literal backslash. `[` and `]` are ordinary literal
 * characters in CodeQL LIKE and need no escaping. Backslash is escaped FIRST so
 * the escapes added for `%`/`_` are not themselves re-escaped. `replaceAll` is
 * literal (non-regex) substitution.
 */
bindingset[s]
private string likeEscape(string s) {
  result = s.replaceAll("\\", "\\\\").replaceAll("%", "\\%").replaceAll("_", "\\_")
}

/**
 * The markup template root resolved from a `.uc` render path argument. Match is
 * syntactic: the root file's relative path ends with the literal path, or its
 * base name equals it. Dynamic paths resolve to nothing (inconclusive).
 *
 * R1 (issue #194): real luci render paths are EXTENSIONLESS (`sysauth`,
 * `themes/footstrap/partials/head`). The luci runtime builds the on-disk path as
 * `${template_directory}/${path}.ut` with
 * `const template_directory = '/usr/share/ucode/luci/template'`
 * (luci@b2e0be4b modules/luci-base/ucode/runtime.uc:7, appended at :119). The
 * repo-layout projection of that install prefix is a `template/` path component,
 * so a literal `P` also resolves a root whose relative path matches
 * `%/template/P.ut` (install-faithful suffix) or whose base name is `P.ut`
 * (the same syntactic basename over-approximation the as-written matcher already
 * uses; it admits same-named theme roots, e.g. `sysauth` -> luci-base + theme
 * `sysauth.ut`). Only static literals/concatenations resolve; dynamic stays
 * inconclusive. The `.ut`-append disjuncts only fire for extensionless `P`
 * (a `P` already ending in `.ut` yields `P.ut.ut`, which matches nothing).
 * The literal `P` is `likeEscape`d before interpolation into the `matches`
 * patterns so `%`/`_` in a real path stay literal (gate finding 1).
 */
predicate resolvedTemplateRoot(UCODE::AstNode pathArg, UcodeMarkup::Markup root) {
  exists(string p | p = pathLiteral(pathArg) |
    root.getLocation().getFile().getRelativePath().matches("%/" + likeEscape(p))
    or
    root.getLocation().getFile().getRelativePath() = p
    or
    root.getLocation().getFile().getBaseName() = p
    or
    root.getLocation().getFile().getRelativePath().matches("%/template/" + likeEscape(p) + ".ut")
    or
    root.getLocation().getFile().getBaseName() = p + ".ut"
  )
}

/**
 * Holds if a `.uc` render path argument is dynamic/computed (inconclusive).
 * Covers both the loadfile path argument and the path ACTUAL at an admitted R2
 * `runtime.render(<path>, <scope>)` entry site (dispatcher.uc:953/:960 shape):
 * a dynamic entry path resolves no root and is recorded inconclusive, never
 * guessed (D4). Gate finding 3 (#196).
 */
predicate inconclusiveRenderPath(UCODE::AstNode pathArg) {
  (
    exists(TemplateLoadCall load | pathArg = load.getPathArgument())
    or
    runtimeRenderEntry(_, pathArg, _)
  ) and
  not exists(pathLiteral(pathArg))
}

/**
 * A top-level scope name passed to a render call, with its `.uc` value node and
 * the resolved template root (D1).
 */
predicate renderScopeName(
  UCODE::CallExpression call, UcodeMarkup::Markup root, string name, UCODE::AstNode value
) {
  exists(TemplateLoadCall load, UCODE::Object scope, UCODE::Pair p, UCODE::AstNode pathArg |
    renderPathScope(call, load, pathArg, scope) and
    resolvedTemplateRoot(pathArg, root) and
    p = scope.getChild(_) and
    name = propertyName(p.getKey()) and
    value = p.getValue()
  )
}

/**
 * Taint of a render scope value: directly locally tainted, or an identifier
 * whose same-method binding is tainted (mirrors `taintReachesSink`).
 */
predicate scopeValueTainted(UCODE::AstNode value) {
  locallyTainted(value)
  or
  exists(UCODE::Identifier use, RequestArgsAccess src |
    use = value and
    sameRpcMethod(src, use) and
    taintedBinding(src, use.getValue())
  )
}

/** The root scope identifier of a markup expression (walks `.field` chains). */
private UcodeMarkup::Identifier rootIdentifier(UcodeMarkup::AstNode n) {
  result = n
  or
  exists(UcodeMarkup::MemberExpression m | m = n |
    result = rootIdentifier(m.getObject())
  )
}

/** Holds if `c` is a call to a known D2 sanitizer identity. */
private predicate sanitizerCall(UcodeMarkup::CallExpression c) {
  c.getFunction().(UcodeMarkup::Identifier).getValue() in ["entityencode", "striptags"]
}

/**
 * Unwrap nested `entityencode`/`striptags` sanitizer calls to the innermost
 * non-sanitizer expression (recursive: a chain such as
 * `entityencode(striptags(hostname))` resolves to `hostname`, not to silence).
 * Recursion is well-founded on the finite AST child relation. A sanitizer call
 * with no argument 0 yields no result (malformed shape, out of scope).
 */
private UcodeMarkup::AstNode unwrapSanitizer(UcodeMarkup::AstNode expr) {
  exists(UcodeMarkup::CallExpression c | c = expr and sanitizerCall(c) |
    result = unwrapSanitizer(c.getArguments().getChild(0))
  )
  or
  not exists(UcodeMarkup::CallExpression c | c = expr and sanitizerCall(c)) and
  result = expr
}

/** The root scope identifier referenced by a substitution tag (D1). */
private UcodeMarkup::Identifier substitutionRootIdentifier(UcodeMarkup::ExpressionTag tag) {
  result = rootIdentifier(unwrapSanitizer(tag.getChild()))
}

/** D2: `entityencode(x, true)` — attribute-safe full barrier. */
predicate attributeSafeBarrier(UcodeMarkup::ExpressionTag tag) {
  exists(UcodeMarkup::CallExpression c |
    c = tag.getChild() and
    c.getFunction().(UcodeMarkup::Identifier).getValue() = "entityencode" and
    c.getArguments().getChild(1) instanceof UcodeMarkup::True
  )
}

/** D2: bare `entityencode(x)` — encodes only `< & >`, NOT quote-safe (partial). */
predicate bareEntityencode(UcodeMarkup::ExpressionTag tag) {
  exists(UcodeMarkup::CallExpression c |
    c = tag.getChild() and
    c.getFunction().(UcodeMarkup::Identifier).getValue() = "entityencode" and
    not c.getArguments().getChild(1) instanceof UcodeMarkup::True
  )
}

/** D2: `striptags(x)` — removes tags, not attribute-safe, not a barrier. */
predicate striptagsOnly(UcodeMarkup::ExpressionTag tag) {
  exists(UcodeMarkup::CallExpression c |
    c = tag.getChild() and
    c.getFunction().(UcodeMarkup::Identifier).getValue() = "striptags"
  )
}

/**
 * Sanitizer strength label for a substitution tag (D2/D3). Composition rule for
 * nested chains: the label is the OUTERMOST sanitizer call's strength (the call
 * applied last to the rendered value); inner layers never upgrade it. An
 * outermost `entityencode(x, true)` still excludes the sink entirely
 * (`attributeSafeBarrier`). Understating protection is the conservative
 * direction — the sink stays attributed rather than vanishing.
 */
private string sinkStrength(UcodeMarkup::ExpressionTag tag) {
  bareEntityencode(tag) and result = "partial-entityencode"
  or
  striptagsOnly(tag) and result = "striptags-not-barrier"
  or
  not bareEntityencode(tag) and not striptagsOnly(tag) and result = "raw"
}

/**
 * D1/D3 render-scope -> substitution sink bridge. A substitution in the resolved
 * template references a tainted top-level render scope name and is not behind an
 * attribute-safe barrier. `strength` labels the sanitizer state. This is a
 * syntactic association, not a `localFlowStep` edge.
 */
predicate substitutionSink(
  UcodeMarkup::ExpressionTag tag, string name, UCODE::CallExpression call, string strength
) {
  exists(UcodeMarkup::Markup root, UCODE::AstNode value |
    renderScopeName(call, root, name, value) and
    scopeValueTainted(value) and
    tag = root.getAFieldOrChild*() and
    substitutionRootIdentifier(tag).getValue() = name and
    not attributeSafeBarrier(tag) and
    strength = sinkStrength(tag)
  )
}

/** Syntactic literal value of a markup string node (quoted or literal template). */
private string markupStringLiteral(UcodeMarkup::AstNode n) {
  exists(UcodeMarkup::String s | s = n |
    result =
      strictconcat(int i, UcodeMarkup::StringFragment frag | frag = s.getChild(i) |
        frag.getValue() order by i
      )
  )
  or
  exists(UcodeMarkup::TemplateString ts |
    ts = n and
    not exists(UcodeMarkup::TemplateSubstitution sub | sub = ts.getChild(_))
  |
    result =
      strictconcat(int i, UcodeMarkup::StringFragment frag | frag = ts.getChild(i) |
        frag.getValue() order by i
      )
  )
}

/** A markup property name (identifier key or quoted string key). */
private string markupPropertyName(UcodeMarkup::AstNode key) {
  result = key.(UcodeMarkup::PropertyIdentifier).getValue()
  or
  result = key.(UcodeMarkup::Identifier).getValue()
  or
  result = markupStringLiteral(key)
}

/**
 * The markup root resolved from a markup-side include path argument (D4).
 * R1 (issue #194): include paths are extensionless too (`themes/footstrap/
 * partials/head`, `header`); the same `template_directory/P.ut` install rule as
 * `resolvedTemplateRoot` applies (runtime.uc:7/:119 at the pin). Calls from
 * the installed LuCI template root resolve within that root. Dynamic include
 * paths stay inconclusive.
 */
predicate resolvedIncludeRoot(UcodeMarkup::AstNode pathArg, UcodeMarkup::Markup root) {
  exists(string p, string target |
    p = markupStringLiteral(pathArg) and
    target = root.getLocation().getFile().getRelativePath() and
    (
      // LuCI include forwards the literal to render_any, which appends .ut
      // beneath the installed template root without searching theme directories.
      pathArg.getLocation().getFile().getRelativePath().matches("usr/share/ucode/luci/template/%") and
      target = "usr/share/ucode/luci/template/" + p + ".ut"
      or
      not pathArg.getLocation().getFile().getRelativePath().matches("usr/share/ucode/luci/template/%") and
      (
        target.matches("%/" + likeEscape(p))
        or target = p
        or root.getLocation().getFile().getBaseName() = p
        or target.matches("%/template/" + likeEscape(p) + ".ut")
        or root.getLocation().getFile().getBaseName() = p + ".ut"
      )
    )
  )
}

/**
 * D4 include scope join: an `{% include(path, { name: name }) %}` in `parent`
 * resolves to `child` and passes the same-named identifier through. The included
 * template's substitution referencing `name` inherits the parent's taint for
 * `name`. Dynamic include paths join nothing (inconclusive).
 *
 * R1 (issue #194): object SHORTHAND `{ name }` is a direct
 * `shorthand_property_identifier` child of the object (NOT a `pair`), and is
 * exactly `{ name: name }` — the same-named-identifier pass-through D4 joins.
 * The pinned footstrap header.ut shorthand includes (:75/:166/:208) join this
 * way; without this disjunct the 3 shorthand includes reconcile to 0 joins.
 */
predicate includeScopeJoin(
  UcodeMarkup::Markup parent, UcodeMarkup::Markup child, string name
) {
  exists(UcodeMarkup::CallExpression inc, UcodeMarkup::Object scope |
    inc = parent.getAFieldOrChild*() and
    inc.getFunction().(UcodeMarkup::Identifier).getValue() = "include" and
    resolvedIncludeRoot(inc.getArguments().getChild(0), child) and
    scope = inc.getArguments().getChild(1)
  |
    exists(UcodeMarkup::Pair p |
      p = scope.getChild(_) and
      name = markupPropertyName(p.getKey()) and
      p.getValue().(UcodeMarkup::Identifier).getValue() = name
    )
    or
    name = scope.getChild(_).(UcodeMarkup::ShorthandPropertyIdentifier).getValue()
  )
}

/** Holds if a markup include path argument is dynamic/computed (inconclusive). */
predicate inconclusiveIncludePath(UcodeMarkup::CallExpression inc) {
  inc.getFunction().(UcodeMarkup::Identifier).getValue() = "include" and
  not exists(markupStringLiteral(inc.getArguments().getChild(0)))
}

/**
 * D4 include-bridge sink: a substitution in an included template references a
 * name joined from a tainted render scope in the parent template.
 */
predicate includeSubstitutionSink(
  UcodeMarkup::ExpressionTag tag, string name, UCODE::CallExpression call, string strength
) {
  exists(UcodeMarkup::Markup parent, UcodeMarkup::Markup child, UCODE::AstNode value |
    renderScopeName(call, parent, name, value) and
    scopeValueTainted(value) and
    includeScopeJoin(parent, child, name) and
    tag = child.getAFieldOrChild*() and
    substitutionRootIdentifier(tag).getValue() = name and
    not attributeSafeBarrier(tag) and
    strength = sinkStrength(tag)
  )
}

/**
 * The rendered value of a render call reaches an exec-family sink
 * (`system`/`popen`): the call result is bound to a name used as a sink argument
 * in the same file. Syntactic, same-file; not CFG/SSA.
 */
predicate renderResultReachesExec(UCODE::CallExpression render, NamedCall execSink) {
  exists(UCODE::VariableDeclarator d, UCODE::Identifier use |
    d.getValue() = render and
    use.getValue() = d.getName().getValue() and
    use.getParent*() = execSink.getArgument(_) and
    use.getLocation().getFile() = d.getLocation().getFile()
  ) and
  (execSink instanceof BuiltinSystemCall or execSink instanceof NamedFsPopenCall)
}

/**
 * Model-dependent exec diagnostic: a taint-carrying substitution (D1/D3) in a
 * template whose rendered value reaches an exec-family sink. The interpolation
 * boundary is model-dependent (no value node); this is a labeled diagnostic, not
 * a demonstrated `path_found`.
 */
predicate interpolationExecDiagnostic(
  UcodeMarkup::ExpressionTag tag, string name, NamedCall execSink
) {
  exists(UCODE::CallExpression render |
    substitutionSink(tag, name, render, _) and
    renderResultReachesExec(render, execSink)
  )
}