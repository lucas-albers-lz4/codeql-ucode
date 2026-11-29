/** @name Issue 182 testing-only mapping guard mutation
 * @kind table
 * @id ucode/testing/issue182-bridge-mapping-mutation
 */
import Bridge
from UCODE::CallExpression call, UCODE::Pair pair, UcodeMarkup::ExpressionTag tag,
  UcodeMarkup::Identifier read
where fixtureBridge(call, pair, tag, read, true, false)
select call, pair, pair.getKey(), pair.getValue(), tag, read
