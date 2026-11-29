/** @name Issue 182 lexical name guard mutation
 * @kind table
 * @id ucode/testing/issue182-bridge-source-projection-mutation
 */
import Bridge
from string logical, string template
where logical = ["error404", "error500", "missing", "../decoy/error500", "/error500"] and
  template = "modules/luci-base/ucode/template/" + logical + ".ut"
select logical, template
