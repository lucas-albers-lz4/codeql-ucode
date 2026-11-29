/** @name Issue 182 markup prefix AST inventory
 * @kind table
 * @id ucode/testing/issue182-bridge-inventory
 */
import codeql.ucode.Markup

from UcodeMarkup::AstNode n, UcodeMarkup::AstNode parent
where n.getLocation().getFile().getBaseName() = "error500.ut" and
  (parent = n.getParent() or not exists(n.getParent()) and parent = n)
select n, parent, n.getParentIndex(), n.getAPrimaryQlClass(), n.toString()
