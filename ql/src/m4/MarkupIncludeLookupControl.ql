import codeql.ucode.MarkupBridge
import codeql.ucode.ast.internal.TreeSitter

from UcodeMarkup::CallExpression call, string target
where
  call.getLocation().getFile().getRelativePath() =
    "usr/share/ucode/luci/template/include-lookup-control.ut" and
  call.getFunction().(UcodeMarkup::Identifier).getValue() = "include" and
  (
    exists(UcodeMarkup::Markup root |
      resolvedIncludeRoot(call.getArguments().getChild(0), root) and
      target = root.getLocation().getFile().getRelativePath()
    )
    or
    inconclusiveIncludePath(call) and target = "dynamic"
    or
    not inconclusiveIncludePath(call) and
    not exists(UcodeMarkup::Markup root |
      resolvedIncludeRoot(call.getArguments().getChild(0), root)
    ) and target = "unresolved"
  )
select call, target
