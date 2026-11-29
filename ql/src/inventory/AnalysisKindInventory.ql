/**
 * @name Extracted syntax analysis-policy inventory
 * @description Named syntax policy memberships and unknown concrete kinds; no path or coverage claim.
 * @kind table
 * @id ucode/inventory/analysis-kind-policy
 */
import codeql.ucode.AnalysisKindInventory

from UCODE::AstNode n, string kind, string status
where
  namedAnalysisKind(n, kind, status)
  or not concreteAnalysisKind(n) and kind = n.getAPrimaryQlClass() and status = "unknown"
select n, n.getLocation().getFile().getRelativePath(), n.getLocation().getStartLine(),
  n.getLocation().getStartColumn(), n.getLocation().getEndLine(), n.getLocation().getEndColumn(),
  kind, status
