# Issue 182: testing-only markup prefix association

This pilot associates a literal scope-object pair at a selected render-shaped
call with a direct identifier substitution in a selected template. It uses
fixture-specific assumed call identities. For two real calls, a restricted
single-segment literal is mapped to a source-tree template path by appending
`.ut` under the pinned LuCI template directory; synthetic controls also use
source-path projection, while other fixtures retain explicit mappings in
`Bridge.qll`. A matching name or call spelling alone does not
establish LuCI runtime identity or an installed template path. The relation is
not a data-flow edge and no production query imports it. It does not establish
execution, taint, HTML context, sanitization, exploitability, or completeness.
Markup routing remains `inconclusive` / `markup_not_modeled`.

The candidate's call must be the selected full source span, with a direct,
non-optional `runtime.render` shape; this is a syntactic check, not a binding
proof. The first argument must be the mapped literal, and the second must be
an object of unique, direct identifier-keyed pairs. The template prefix before
the selected tag may contain only raw text, comment tags and direct identifier
tags. A preceding include, statement, declaration, write or unsupported
expression prevents association. Unsupported later content is reported as
`inconclusive_template_remainder` even if an earlier conditional association
exists. Unresolved receiver, dynamic path, missing mapping, unsupported scope,
and diagnostics have explicit statuses. An explicit-scope name absent result
says nothing about inherited or otherwise unobserved scope. No sanitizer is
modeled.

The source-path rule is a conditional source-tree projection, not evidence of
installed bytes or symlink identity. It recognizes only ASCII alphanumeric,
underscore and hyphen logical names. The selected dispatcher receiver remains
an assumption independently of the path. Missing, dynamic and unsupported paths
remain inconclusive. The inventory rejects symlinks and checks exact files.
A same-basename template outside the selected root is a negative control.
The duplicate-markup-root guard is defensive; this regular-file source tree
does not exercise duplicate extracted roots at the same relative path.

The real source controls are LuCI `b2e0be4b46ec0fd43394c081fa7c50657af14011`:
`modules/luci-base/ucode/dispatcher.uc` and `ucode/template/{error404,error500}.ut`,
retaining their upstream copyright and license headers. At dispatcher line 27 the literal `error404` projects to its template,
but the include at template line 7 precedes `{{ message }}` at line 11: no
prefix association is reported and the remainder stays inconclusive. At line 44
an assumed runtime receiver passes the literal logical name `error500` and an
object containing `title` and `message`; these names appear as direct tags at
template lines 58 and 59. `luci.mk:85,216` installs the ucode tree under
`/usr/share/ucode/luci`, and `runtime.uc:7,74-80,118-129,140-142` gives the
conditional name-to-template and scope behavior. The dispatcher receiver is a
mutable variable (`dispatcher.uc:13,21,888`), and identity is not established by
this pilot. The template's subsequent conditional is outside the supported
prefix, so the candidate also reports `inconclusive_template_remainder`.

The standalone runner uses a fresh database and asserts exact fixture inventory,
source hashes, routing, extraction results, diagnostic locations, selected
source and template entity spans and parent identities, all candidate statuses,
and four failure mutations. Controls cover literal mismatch, dynamic path,
untrusted receiver, duplicate, computed and spread keys, scope variable,
preceding include and declaration, malformed markup, different scope name,
and a same-line call decoy with the same receiver, path and key. Source-path controls include a same-basename file outside the source root, missing and unsupported literals, and a dynamic path. A root-guard mutation admits the same-basename decoy; a separate lexical-guard mutation admits forbidden names even without a matching file. Removing name equality admits the
near-miss; removing mapping equality admits the wrong-literal-path call. These
are fixture-specific controls, not a corpus completeness measurement. A pinned
same-line source search found three literal-object render shapes (dispatcher
lines 27, 44, 805); it does not cover multiline or other spellings.

Run with the physical CodeQL 2.27.4 executable and a compatible extractor pack:

```sh
export CODEQL=/absolute/path/to/codeql-2.27.4/codeql
export UCODE_EXTRACTOR_PACK=/absolute/path/to/extractor-pack
export UCODE_EXTRACTOR_PACK_SOURCE_REVISION='revision-that-produced-the-pack'
export ISSUE182_BRIDGE_OUT=/absolute/path/to/a/new/output-directory
python3 scripts/issue182-bridge-pilot.py
```

The runner retains commands, output, input hashes, routing and query results.
CodeQL library resolution is checked before extraction. It deliberately fails
under optimized Python because its evidence checks use assertions. On local
macOS, a pack built from producer revision `104a398` was reused after an empty
extractor and pack-script diff to base `0984570`; it was not rebuilt at this
head. Earlier evidence used base `de8df30`. Its extractor binary SHA-256 was
`ba8101bf4d851ce8c81915ca4c1f1e6382cb7f6cb12d77aa388f9148fdc03e18`.
The dedicated Linux workflow rebuilds the pack at its checked-out revision.
Further rules, includes, expression semantics, scope propagation, and the
production promotion gates remain outside this pilot.
