// R2 NEGATIVE (#194): cross-file runtime.render with a CONSTANT scope value (no
// taint, D1) -> NO sink.
let methods = { r2neg: { call: function(request) {
  runtime.render("r2neg", { hostname: 'constant' });
} } };
