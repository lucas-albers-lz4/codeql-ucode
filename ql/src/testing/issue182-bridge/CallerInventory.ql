/** @name Issue 182 caller AST inventory
 * @kind table
 * @id ucode/testing/issue182-bridge-caller-inventory
 */
import codeql.ucode.ast.internal.TreeSitter

from UCODE::AstNode n, UCODE::AstNode parent
where n.getLocation().getFile().getBaseName() = "dispatcher.uc" and
  n.getLocation().getStartLine() >= 44 and n.getLocation().getEndLine() <= 53 and
  parent = n.getParent()
select n, parent, n.getParentIndex(), n.getAPrimaryQlClass(), n.toString()
