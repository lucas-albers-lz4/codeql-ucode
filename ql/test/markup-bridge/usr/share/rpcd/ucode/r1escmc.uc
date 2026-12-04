// R1 LIKE-wildcard escape, MULTI-COMPONENT positive (#196 gate finding 1). The
// extensionless path "sub/m%_x/head" resolves its install-layout root ONLY via
// the escaped "%/template/sub/m\%\_x/head.ut" matcher (the basename is "head.ut",
// not "sub/m%_x/head.ut", so no exact-equality disjunct fires). If likeEscape
// over-escaped and broke legitimate install-layout resolution, this sink would
// vanish — guarding the escape in the other direction from the near-miss negative.
let methods = { r1escmc: { call: function(request) {
  let h = request.args.h;
  let tmpl = loadfile("sub/m%_x/head", { raw_mode: false });
  tmpl({ hostname: h });
} } };