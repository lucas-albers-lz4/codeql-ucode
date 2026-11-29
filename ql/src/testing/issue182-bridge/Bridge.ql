/** @name Issue 182 testing-only conditional prefix association
 * @kind table
 * @id ucode/testing/issue182-bridge
 */
import Bridge
from UCODE::CallExpression call, UCODE::Pair pair, UcodeMarkup::ExpressionTag tag,
  UcodeMarkup::Identifier read
where fixtureBridge(call, pair, tag, read, true, true)
select call, pair, pair.getKey(), pair.getValue(), tag, read
