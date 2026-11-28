let methods = { test: { call: function(request) {
  let tmpl = loadfile("tpl/negative.ut", { raw_mode: false });
  tmpl({ hostname: "static-value" });
} } };
