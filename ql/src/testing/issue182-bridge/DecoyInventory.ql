/** @name Issue 182 independent same-line call inventory
 * @kind table
 * @id ucode/testing/issue182-bridge-decoy-inventory
 */
import codeql.ucode.ast.internal.TreeSitter
from UCODE::CallExpression call
where call.getLocation().getFile().getRelativePath() = "positive.uc"
select call
