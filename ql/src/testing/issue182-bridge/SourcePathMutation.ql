/** @name Issue 182 source root guard mutation
 * @kind table
 * @id ucode/testing/issue182-bridge-source-path-mutation
 */
import Bridge
from string logical, UcodeMarkup::Markup root
where logical = ["error404", "error500", "missing", "../decoy/error500", "/error500"] and
  logical.regexpMatch("[A-Za-z0-9_-]+") and
  root.getLocation().getFile().getBaseName() = logical + ".ut"
select logical, root
