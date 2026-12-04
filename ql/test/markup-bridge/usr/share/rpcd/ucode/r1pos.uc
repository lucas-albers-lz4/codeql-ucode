// R1 POSITIVE (#194): extensionless render path "r1pos" resolves the install-
// layout root usr/share/ucode/luci/template/r1pos.ut via the template_directory/
// P.ut rule (runtime.uc:7/:119). h is request.args-derived (D1 taint).
let methods = { r1pos: { call: function(request) {
  let h = request.args.h;
  let tmpl = loadfile("r1pos", { raw_mode: false });
  tmpl({ hostname: h });
} } };
