let methods = { test: { call: function(request) {
  let h = request.args.h;
  let tmpl = loadfile(request.args.tpl, { raw_mode: false });
  tmpl({ hostname: h });
} } };
