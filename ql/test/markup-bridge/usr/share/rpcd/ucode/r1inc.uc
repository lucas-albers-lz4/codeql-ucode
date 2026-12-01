// R1 shorthand-include control (#194): extensionless render path "r1parent" +
// extensionless include "r1child" with object SHORTHAND { hostname } (a
// shorthand_property_identifier, not a pair). The include scope join passes the
// same-named identifier through (D4) -> include sink in r1child.ut.
let methods = { r1inc: { call: function(request) {
  let h = request.args.h;
  let tmpl = loadfile("r1parent", { raw_mode: false });
  tmpl({ hostname: h });
} } };
