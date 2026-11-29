/** @name Issue 182 source path controls
 * @kind table
 * @id ucode/testing/issue182-bridge-source-path-controls
 */
import Bridge
from string logical, UcodeMarkup::Markup root
where logical = ["error404", "error500", "missing", "../decoy/error500", "/error500"] and
  sourcePath(logical, root.getLocation().getFile().getRelativePath())
select logical, root
