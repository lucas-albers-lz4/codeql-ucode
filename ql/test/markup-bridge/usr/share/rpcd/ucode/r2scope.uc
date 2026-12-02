// R2 METHOD-SCOPING NEAR-MISS (#196 gate finding 2): the tainted scope object
// `scope` is bound inside r2scopeA's call function, but the runtime.render call
// that uses `scope` lives in the SIBLING r2scopeB call function. scopeObject must
// NOT join a same-named binding from another function -> NO renderCall row for
// this file and NO r2scope.ut sink. (Before the fix the same-file identifier
// lookup joined the cross-function scope and produced a spurious render call.)
let methods = {
  r2scopeA: { call: function(request) {
    let h = request.args.h;
    let scope = { hostname: h };
  } },
  r2scopeB: { call: function(request) {
    runtime.render("r2scope", scope);
  } }
};
