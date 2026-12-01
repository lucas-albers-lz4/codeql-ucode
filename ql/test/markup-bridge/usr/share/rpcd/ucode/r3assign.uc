// method-identity POSITIVE form (b) (#194): `methods.<name> = { call: ... }`
// assignment table (tailscale.uc shape). The scope value `alias` is tainted only
// via a same-method binding; sameRpcMethod holds ONLY because rpcCallFn now
// admits the assignment-table form. Without R3 this sink would not fire.
const methods = {};
methods.r3assign = { call: function(request) {
  let h = request.args.h;
  let alias = h;
  let tmpl = loadfile("tpl/r3assign.ut", { raw_mode: false });
  tmpl({ hostname: alias });
} };
