/**
 * @name Markup substitution sink (render-scope bridge)
 * @description Lists taint-carrying template substitutions reached from a
 *              render-call top-level scope name (D1/D3) or an include scope join
 *              (D4). Arg-sensitive sanitizer strength is labeled (D2). This is a
 *              bounded syntactic association across a model-dependent
 *              interpolation boundary, NOT a localFlowStep edge and NOT
 *              path_found. Testing only.
 * @kind problem
 * @problem.severity recommendation
 * @id ucode/m4/markup-substitution-sink
 * @tags testing
 */

import codeql.ucode.MarkupBridge
import codeql.ucode.ast.internal.TreeSitter

from UcodeMarkup::ExpressionTag tag, string name, string strength, string via
where
  substitutionSink(tag, name, _, strength) and via = "render"
  or
  includeSubstitutionSink(tag, name, _, strength) and via = "include"
select tag,
  "markup substitution sink [" + via + "]: scope name '" + name + "' (" + strength +
    ") - model-dependent interpolation boundary, not path_found"