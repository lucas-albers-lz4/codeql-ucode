// R1 LIKE-wildcard escape POSITIVE/NEGATIVE pair (#196 gate finding 1). The
// literal render path "w%ld_head" contains the CodeQL LIKE metacharacters `%`
// and `_`. Before likeEscape, the install-layout matcher "%/template/w%ld_head.ut"
// treated them as wildcards and ALSO resolved the near-miss sibling
// "wXldYhead.ut" (`%`->X, `_`->Y). After escaping, only the literal root
// "w%ld_head.ut" resolves; "wXldYhead.ut" must yield NO sink (the new negative).
let methods = { r1esc: { call: function(request) {
  let h = request.args.h;
  let tmpl = loadfile("w%ld_head", { raw_mode: false });
  tmpl({ hostname: h });
} } };