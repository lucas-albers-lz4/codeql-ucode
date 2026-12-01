// method-identity NEAR-MISS (#194): arrow call: method, binding-tainted scope
// alias, but the template guards with entityencode(x, true) (D2) -> NO sink even
// though R3 admits the method.
let methods = { r3barrier: { call: (request) => {
  let h = request.args.h;
  let alias = h;
  let tmpl = loadfile("tpl/r3barrier.ut", { raw_mode: false });
  tmpl({ hostname: alias });
} } };
