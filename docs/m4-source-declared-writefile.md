# Source-declared writefile call inventory

`SourceDeclaredFsWritefileCall` identifies a direct named `fs` import
and an eligible `writefile(path, data)` call. It requires exactly two
non-spread expression arguments and reuses the file-wide guard for competing
bindings and writes. The model exposes the raw first argument as syntax.

The explicit `WritefileSourceCalls.ql` query lists the call and its first
argument. The filesystem binding smoke verifies one matching two-argument
call and excludes one- and three-argument forms, a different module, and a
shadowed import. These rows describe source attribution. They leave file
effects, path values, runtime resolution, and data flow unresolved.
