/** @name Issue 182 independent parent inventory for selected witness entities
 * @kind table
 * @id ucode/testing/issue182-bridge-parents
 */
import Bridge
from UCODE::CallExpression call, UCODE::Pair pair, UcodeMarkup::ExpressionTag tag,
  UcodeMarkup::Identifier read
where fixtureBridge(call, pair, tag, read, true, true)
select call, pair, pair.getParent(), pair.getParentIndex(), pair.getKey(), pair.getKey().getParent(),
  pair.getKey().getParentIndex(), pair.getValue(), pair.getValue().getParent(),
  pair.getValue().getParentIndex(), tag, tag.getParent(), tag.getParentIndex(),
  read, read.getParent(), read.getParentIndex(), call.getArguments().getChild(1)
