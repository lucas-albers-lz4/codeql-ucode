# Issue #182 Phase 1 — markup production-dataflow bridge

Status: implementation branch `markup-bridge-phase1-182`. This document records the
approved design (D1–D4), the boundary-honesty contract, the AST census verdicts,
and the discrepancies found between the work brief and the source at the base.

Base: `origin/main` = `c6838575777ede30377083908a8313bd9caa29b5` (recorded in
`evidence/base-sha.txt`). Design work referenced commit
`9166af76cf6944e1b3ea5856a9176366a1f7a6ee`.

## Approved design (binding)

- **D1 granularity.** Taint attaches to TOP-LEVEL SCOPE NAMES passed to the
  template render call: `loadfile(path, { raw_mode: false })` bound to a name,
  then called with one scope object. Templates reference bare names such as
  `boardinfo.hostname`; ordinary `.field` access flows within the template
  expression. No whole-table taint, no per-deep-field call-site matching
  (defeated by proto-chain scope inheritance and include re-scoping).
- **D2 sanitizers (arg-sensitive).** The ucode interpreter has NO HTML-escape
  function; `{{ expr }}` compiles to a single raw `I_PRINT`. Sanitizer identities
  come from luci's contrib module `ucode-mod-html`. Verified against
  `luci-fork/contrib/package/ucode-mod-html/src/html.c` `uc_html_entityencode`:
  - non-string input returns NULL (cannot guard object/array substitutions);
  - bare `entityencode(x)` encodes only `< & >` (NOT quote-safe);
  - `entityencode(x, true)` (second arg truish) additionally encodes `"` and `'`
    (attribute-safe);
  - `striptags` removes tags, not attribute-safe.
  A bare `entityencode(x)` in an attribute-ish position is NOT a full barrier;
  `striptags` alone is not a barrier.
  - Nested sanitizer chains (`entityencode(striptags(x))`) unwrap recursively
    to the root scope identifier; a chain is never silently dropped. The
    strength label is the OUTERMOST call's D2 strength (applied last); inner
    layers never upgrade it. An outermost `entityencode(x, true)` still excludes
    the sink. Understating protection is the conservative direction (the sink
    stays attributed). Witnesses: `nested.ut`, `nested_rev.ut`,
    `nested_barrier.ut` (absent).
- **D3 sinks.** EVERY substitution (`{{ }}`) is a sink — one output form.
  Substitution of an object/array is an HTML sink (JSON stringification does not
  escape `< > &`).
- **D4 bridge.** `{% include(path, { ... }) %}` is a scope-join edge (same-named
  identifiers flow). Dynamic/computed include or render paths are recorded
  `inconclusive`, never guessed.

## Boundary honesty (non-negotiable)

Template STRING AST nodes intentionally have NO dataflow value node
(`ql/lib/codeql/ucode/dataflow/internal/DataFlowPrivate.qll` `valueNode` note:
templates "have neither"). The shipped test
`ql/src/extractor-smoke/TemplateNoValueFlow.ql` REQUIRES an empty result for
substitution→template `localFlowStep`. This bridge therefore adds NO
value-preserving `localFlowStep` edge across the interpolation boundary. It is a
labeled, explicit, syntactic construct (option (a) from the design):

1. a render-scope→substitution sink bridge per D1/D3, and
2. an m4 diagnostic (`MarkupInterpolationExec.ql`) listing taint-carrying
   substitution expressions whose template value reaches an exec-family sink
   (`system`/`popen`), labeled **model-dependent**.

Both are bespoke syntactic associations in the spirit of `m3/Models.qll`
(`RequestArgsAccess`, `locallyTainted`, `taintReachesSink`), not generic dataflow
edges. `TemplateNoValueFlow.ql` stays green by construction.

## AST census verdicts — all 19 "extracted-only" rows are WRONG

Every one of the 19 markup kinds the census listed as "extracted-only" already
has a generated AST class in
`ql/lib/codeql/ucode/ast/internal/TreeSitter.qll`, module `UcodeMarkup`, at the
base AND at design commit `9166af76`. Verdict (a): cite the existing class; mark
the census row wrong. No new AST classes, no synthetic classes. The
`*_tag_{open,close,trim_*}` / `lstrip_open` kinds are token punctuation wrappers,
but they still have generated `Token` subclasses, so the census "extracted-only"
claim is incorrect for them too.

| # | grammar kind | existing class | TreeSitter.qll line | dbtype |
|---|---|---|---|---|
| 1 | `comment_tag` | `CommentTag` | 1581 | `@ucode_markup_comment_tag` |
| 2 | `expression_tag` | `ExpressionTag` | 1818 | `@ucode_markup_expression_tag` |
| 3 | `markup` | `Markup` | 2190 | `@ucode_markup_markup` |
| 4 | `text_statement` | `TextStatement` | 2620 | `@ucode_markup_text_statement` |
| 5 | `comment_content` | `CommentContent` | 1575 | `@ucode_markup_token_comment_content` |
| 6 | `comment_tag_close` | `CommentTagClose` | 1603 | `@ucode_markup_token_comment_tag_close` |
| 7 | `comment_tag_open` | `CommentTagOpen` | 1609 | `@ucode_markup_token_comment_tag_open` |
| 8 | `comment_tag_trim_close` | `CommentTagTrimClose` | 1615 | `@ucode_markup_token_comment_tag_trim_close` |
| 9 | `comment_tag_trim_open` | `CommentTagTrimOpen` | 1621 | `@ucode_markup_token_comment_tag_trim_open` |
| 10 | `expression_tag_close` | `ExpressionTagClose` | 1840 | `@ucode_markup_token_expression_tag_close` |
| 11 | `expression_tag_open` | `ExpressionTagOpen` | 1846 | `@ucode_markup_token_expression_tag_open` |
| 12 | `expression_tag_trim_close` | `ExpressionTagTrimClose` | 1852 | `@ucode_markup_token_expression_tag_trim_close` |
| 13 | `expression_tag_trim_open` | `ExpressionTagTrimOpen` | 1858 | `@ucode_markup_token_expression_tag_trim_open` |
| 14 | `raw_text` | `RawText` | 2319 | `@ucode_markup_token_raw_text` |
| 15 | `statement_tag_close` | `StatementTagClose` | 2439 | `@ucode_markup_token_statement_tag_close` |
| 16 | `statement_tag_lstrip_open` | `StatementTagLstripOpen` | 2445 | `@ucode_markup_token_statement_tag_lstrip_open` |
| 17 | `statement_tag_open` | `StatementTagOpen` | 2451 | `@ucode_markup_token_statement_tag_open` |
| 18 | `statement_tag_trim_close` | `StatementTagTrimClose` | 2457 | `@ucode_markup_token_statement_tag_trim_close` |
| 19 | `statement_tag_trim_open` | `StatementTagTrimOpen` | 2463 | `@ucode_markup_token_statement_tag_trim_open` |

Reproduce: `grep -nE '^  class (CommentContent|CommentTag|ExpressionTag|Markup|RawText|StatementTag|TextStatement)' ql/lib/codeql/ucode/ast/internal/TreeSitter.qll`.

## Discrepancies between the work brief and the source (source wins)

1. **`MarkupCreationCFG.qll` does NOT model render-call creation on the `.uc`
   side.** It is a `.ut`-side bounded ordering graph for default imports and
   top-level function creation (`CallableScope` = a `FunctionExpression` assigned
   at markup top level). Source: `MarkupCreationCFG.qll` header and `clean` /
   `hasTopLevelObservation`. The `.uc` render-call bridge in this PR is NEW.
2. **No prior render/loadfile/include model exists in `ql/lib`.** `m3/Models.qll`
   provides the cited prior art (`stringLiteralValue`, `RequestArgsAccess`,
   `taintReachesSink`, `supportedShellquoteTemplateShape`) but contains no
   `loadfile`/`render`/`include` model (grep empty). Template-path resolution here
   extends `stringLiteralValue` syntactically (`+` concat, literal template
   fragments); anything else is `inconclusive`.
3. **`MarkupCFG.qll` is ordering-only** ("No data flow is modeled"), as the brief
   states; it is not extended by this bridge.

## What this PR does NOT do

- No gate lifted on routing/markup beyond this bridge.
- No `path_found` on any security claim; the bridge produces diagnostic findings
  and a model-dependent exec diagnostic, not a demonstrated exploit path.
- The template boundary remains non-`localFlowStep` by design.

## Installed dispatcher template lookup

For the selected `runtime.render(path, scope)` shape in installed
`usr/share/ucode/luci/dispatcher.uc`, the static target follows the pinned
LuCI runtime's lookup. It appends `.ut` to the path beneath the fixed template
directory. A same-name template in a theme directory can match only when
the path includes that directory. A computed argument remains inconclusive.

The markup bridge smoke checks a duplicate basename, a missing canonical
file, an explicitly qualified theme path, a computed argument, and a path
that already has a `.ut` suffix.
