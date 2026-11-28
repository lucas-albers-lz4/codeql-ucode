let methods = { test: { call: function(request) {
  let h = request.args.h;
  let tmpl = loadfile("tpl/parent_dyn.ut", { raw_mode: false });
  tmpl({ hostname: h });
} } };
