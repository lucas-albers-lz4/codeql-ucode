// method-identity POSITIVE form (a) (#194): object-literal `call:` whose value is
// an ARROW function (docker_rpc.uc shape). The scope value `alias` is tainted only
// via a same-method binding alias <- h <- request.args.h; scopeValueTainted's
// binding branch requires sameRpcMethod, which holds ONLY because rpcCallFn now
// admits arrow call: values. Without R3 this sink would not fire.
let methods = { r3arrow: { call: (request) => {
  let h = request.args.h;
  let alias = h;
  let tmpl = loadfile("tpl/r3arrow.ut", { raw_mode: false });
  tmpl({ hostname: alias });
} } };
