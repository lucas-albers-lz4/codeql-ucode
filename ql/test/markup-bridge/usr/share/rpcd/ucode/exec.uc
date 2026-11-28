let methods = { test: { call: function(request) {
  let h = request.args.h;
  let tmpl = loadfile("tpl/exec.ut", { raw_mode: false });
  let out = tmpl({ hostname: h });
  system(out);
} } };
