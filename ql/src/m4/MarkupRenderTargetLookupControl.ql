/** Exact installed LuCI dispatcher render target lookup controls. */
import codeql.ucode.MarkupBridge
import codeql.ucode.ast.internal.TreeSitter

from UCODE::CallExpression call, UCODE::AstNode path, string target
where
  call.getLocation().getFile().getRelativePath() = "usr/share/ucode/luci/dispatcher.uc" and
  path = call.getArguments().getChild(0) and
  (
    exists(UcodeMarkup::Markup root |
      resolvedTemplateRoot(path, root) and
      target = root.getLocation().getFile().getRelativePath()
    )
    or inconclusiveRenderPath(path) and target = "dynamic"
    or
    not inconclusiveRenderPath(path) and
    not exists(UcodeMarkup::Markup root | resolvedTemplateRoot(path, root)) and
    target = "unresolved"
  )
select call, target
