/**
 * @name Markup bridge inconclusive paths
 * @description Lists dynamic/computed render or include path arguments that the
 *              bounded syntactic bridge cannot resolve. These are recorded
 *              inconclusive, never guessed (D4). Testing only.
 * @kind problem
 * @problem.severity recommendation
 * @id ucode/m4/markup-inconclusive
 * @tags testing
 */

import codeql.ucode.MarkupBridge
import codeql.ucode.ast.internal.TreeSitter

from string kind, string file, int line
where
  exists(UCODE::AstNode p |
    inconclusiveRenderPath(p) and
    kind = "inconclusive-render-path" and
    file = p.getLocation().getFile().getBaseName() and
    line = p.getLocation().getStartLine()
  )
  or
  exists(UcodeMarkup::CallExpression inc |
    inconclusiveIncludePath(inc) and
    kind = "inconclusive-include-path" and
    file = inc.getLocation().getFile().getBaseName() and
    line = inc.getLocation().getStartLine()
  )
select kind, file + ":" + line.toString()