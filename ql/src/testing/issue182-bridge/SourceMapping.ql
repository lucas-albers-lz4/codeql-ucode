/** @name Issue 182 conditional source mapping inventory
 * @kind table
 * @id ucode/testing/issue182-bridge-source-mapping
 */
import Bridge
from UCODE::CallExpression call, string logical, UcodeMarkup::Markup root
where sourceMapping(call, logical, root)
select call, logical, root
