// R2 NEAR-MISS (#194): cross-file runtime.render with a tainted scope, but the
// resolved template guards the substitution with entityencode(x, true) (D2) ->
// NO sink.
let methods = { r2barrier: { call: function(request) {
  let h = request.args.h;
  runtime.render("r2barrier", { hostname: h });
} } };
