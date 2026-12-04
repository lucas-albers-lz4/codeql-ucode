// R1 LIKE-wildcard escape on the INCLUDE side (#196 gate finding 1). The parent
// template includes the literal path "w%ld_inc"; resolvedIncludeRoot interpolates
// it into the same install-layout matcher. After escaping, only "w%ld_inc.ut"
// joins; the near-miss sibling "wXldYinc.ut" must yield NO include sink.
let methods = { r1escinc: { call: function(request) {
  let h = request.args.h;
  let tmpl = loadfile("tpl/r1escparent.ut", { raw_mode: false });
  tmpl({ hostname: h });
} } };