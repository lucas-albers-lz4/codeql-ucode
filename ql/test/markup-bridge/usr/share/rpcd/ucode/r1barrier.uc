// R1 NEAR-MISS (#194): extensionless path "r1barrier" resolves (basename P.ut),
// scope is tainted, but the substitution is behind an attribute-safe barrier
// entityencode(x, true) (D2) -> NO sink.
let methods = { r1barrier: { call: function(request) {
  let h = request.args.h;
  let tmpl = loadfile("r1barrier", { raw_mode: false });
  tmpl({ hostname: h });
} } };
