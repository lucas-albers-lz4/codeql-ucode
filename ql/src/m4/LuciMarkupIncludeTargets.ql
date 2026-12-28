/**
 * @name LuCI markup include target inventory
 * @description Lists direct include syntax in the installed LuCI template root
 *              and the staged target of each supported literal path.
 * @tags testing
 */

import codeql.ucode.MarkupBridge
import codeql.ucode.ast.internal.TreeSitter

private UcodeMarkup::Markup includeTarget(UcodeMarkup::CallExpression call) {
  resolvedIncludeRoot(call.getArguments().getChild(0), result)
}

from UcodeMarkup::CallExpression call, string disposition, string target
where
  call.getLocation().getFile().getRelativePath().matches("usr/share/ucode/luci/template/%") and
  call.getFunction().(UcodeMarkup::Identifier).getValue() = "include" and
  not exists(call.getOptionalChain()) and
  (
    target = includeTarget(call).getLocation().getFile().getRelativePath() and
    disposition = "resolved"
    or
    inconclusiveIncludePath(call) and
    target = "" and
    disposition = "nonliteral"
    or
    not inconclusiveIncludePath(call) and
    not exists(includeTarget(call)) and
    target = "" and
    disposition = "literal_unresolved"
  )
select call, call.getLocation().getFile().getRelativePath(), call.getLocation().getStartLine(),
  call.getLocation().getStartColumn(), disposition, target
