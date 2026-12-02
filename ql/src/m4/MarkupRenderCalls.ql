/**
 * @name Markup render-call inventory (admitted render association sites)
 * @description Test-only inventory of every admitted renderCall site (D1 / R2
 *              shape A `runtime.render(path, scope)` / shape B 3-4-arg wrapper).
 *              Exposes the call expression location so per-shape witnesses
 *              (#196 gate finding 4) and method-scoping negatives (finding 2) can
 *              be asserted independently of the converged template sink.
 *              Bounded syntactic association; not localFlowStep, not path_found.
 * @kind problem
 * @problem.severity recommendation
 * @id ucode/m4/markup-render-calls
 * @tags testing
 */

import codeql.ucode.MarkupBridge
import codeql.ucode.ast.internal.TreeSitter

from UCODE::CallExpression call, TemplateLoadCall load, UCODE::Object scope
where renderCall(call, load, scope)
select call,
  "render-call admitted: " + call.getLocation().getFile().getBaseName() + ":" +
    call.getLocation().getStartLine()
