// R2 DYNAMIC-PATH ENTRY (#196 gate finding 3): a real runtime.render(<path>,
// <scope>) entry site (dispatcher.uc:953/:960 shape) whose path ACTUAL is dynamic
// (request.args-derived). The bounded syntactic bridge cannot resolve the path ->
// inconclusive-render-path, never guessed (D4). No template root resolves, so no
// substitution sink. Before the fix inconclusiveRenderPath only inspected loadfile
// path arguments and silently dropped dynamic entry-path actuals.
let methods = { r2dyn: { call: function(request) {
  let h = request.args.h;
  runtime.render(request.args.tpl, { hostname: h });
} } };
