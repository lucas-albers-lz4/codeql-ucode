// R2 dispatch runtime mirror (#194): faithful to luci@b2e0be4b
// modules/luci-base/ucode/runtime.uc:74-81. render_ucode(path, scope) loads the
// template via loadfile(path, ...) (dynamic path -> inconclusive by design) and
// invokes the 3/4-arg wrappers call(tmplfunc, null, scope ?? {}) (:80) and
// render(call, tmplfunc, null, scope ?? {}) (:78). The scope formal is bound
// through to the wrapper scope actual; `scope ?? {}` coalesces to the scope
// object with an empty fallback.
let runtime = {
  render_ucode: function(path, scope) {
    let tmplfunc = loadfile(path, { raw_mode: false });
    if (this.env.http.closed)
      render(call, tmplfunc, null, scope ?? {});
    else
      call(tmplfunc, null, scope ?? {});
  }
};
