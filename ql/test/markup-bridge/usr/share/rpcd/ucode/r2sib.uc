// R2 FINDING-6 PAIR (#196 gate round 2): both methods render the SAME template
// "r2sib" with a name-bound scope, discriminating nearest- vs shared-ancestor
// function semantics:
//  - r2sibok: scope bound and used inside the SAME callback -> MUST join
//    (renderCall row at line 14; r2sib.ut sink produced). Proves the negative
//    below cannot pass merely because the shape is unresolvable.
//  - r2sib:   scope bound in callback #1, rendered in SIBLING callback #2 ->
//    MUST NOT join under nearest-enclosing-function (the old shared-ancestor
//    sameEnclosingFunction joined them, both being under one method node).
//    No renderCall row at line 19.
let methods = {
  r2sibok: { call: function(request) {
    let h = request.args.h;
    [1].forEach(function(n) { let scope = { hostname: h }; runtime.render("r2sib", scope); });
  } },
  r2sib: { call: function(request) {
    let h = request.args.h;
    [1].forEach(function(n) { let scope = { hostname: h }; });
    [2].forEach(function(n) { runtime.render("r2sib", scope); });
  } }
};
