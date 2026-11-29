/** @name Issue 182 lexical source projection controls
 * @kind table
 * @id ucode/testing/issue182-bridge-source-projection
 */
import Bridge
from string logical, string template
where logical = ["error404", "error500", "missing", "../decoy/error500", "/error500"] and
  sourcePath(logical, template)
select logical, template
