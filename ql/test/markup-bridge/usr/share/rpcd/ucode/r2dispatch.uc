// R2 POSITIVE (#194): cross-file method dispatch runtime.render("r2pos", scope)
// (dispatcher.uc:960 shape). `runtime` stands for the luci runtime module
// (LuCIRuntime); the entry path "r2pos" is extensionless (R1) and the scope name
// hostname is request.args-derived (D1). Resolves r2pos.ut -> render sink.
let methods = { r2dispatch: { call: function(request) {
  let h = request.args.h;
  runtime.render("r2pos", { hostname: h });
} } };
