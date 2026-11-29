/** @name Issue 182 testing-only candidate statuses
 * @kind table
 * @id ucode/testing/issue182-bridge-statuses
 */
import Bridge
from UCODE::CallExpression call, string status
where status = candidateStatus(call)
select call, status
