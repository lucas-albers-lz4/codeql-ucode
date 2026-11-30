/**
 * @name Markup interpolation reaches exec (model-dependent)
 * @description Lists taint-carrying template substitutions (D1/D3) whose
 *              template's rendered value reaches an exec-family sink
 *              (system/popen). The interpolation boundary has no dataflow value
 *              node, so this is a labeled MODEL-DEPENDENT diagnostic, not a
 *              localFlowStep edge and not a demonstrated path_found. Testing
 *              only.
 * @kind problem
 * @problem.severity recommendation
 * @id ucode/m4/markup-interpolation-exec
 * @tags testing
 */

import codeql.ucode.MarkupBridge
import codeql.ucode.ast.internal.TreeSitter

from UcodeMarkup::ExpressionTag tag, string name, NamedCall execSink
where interpolationExecDiagnostic(tag, name, execSink)
select tag,
  "model-dependent: taint-carrying substitution '" + name +
    "' in template whose rendered value reaches " + execSink.getName() +
    " (interpolation boundary - model-dependent, not path_found)"