let methods = { test: { call: function(request) {
  let h = request.args.h;
  let tmpl = loadfile("tpl/nested_barrier.ut", { raw_mode: false });
  tmpl({ hostname: h });
} } };
