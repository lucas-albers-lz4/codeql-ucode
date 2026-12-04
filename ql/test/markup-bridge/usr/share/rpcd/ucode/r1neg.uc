// R1 NEGATIVE (#194): extensionless path "r1neg" resolves, but the scope value is
// a constant (no taint, D1) -> NO sink.
let methods = { r1neg: { call: function(request) {
  let tmpl = loadfile("r1neg", { raw_mode: false });
  tmpl({ hostname: 'constant' });
} } };
