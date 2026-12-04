// method-identity NEGATIVE (#194): arrow call: method (admitted by R3) but the
// scope value is a constant (no taint, D1) -> NO sink.
let methods = { r3neg: { call: (request) => {
  let tmpl = loadfile("tpl/r3neg.ut", { raw_mode: false });
  tmpl({ hostname: 'constant' });
} } };
