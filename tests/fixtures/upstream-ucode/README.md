# Upstream ucode compatibility corpus

The Linux release candidate workflow checks the extraction diagnostics
against the revision in [manifest.json](manifest.json). It uses the
candidate's extractor and CodeQL packs. The first slice covers all four
standalone scripts at that revision and seven extensionless fixtures.

Standalone files retain their exact bytes. Extensionless fixture files
include prose, expected output and optional support files. The check
stages the bytes inside the single `-- Testcase --` section. It gives
template bodies a `.ut` destination and the raw case with upstream
`-- Args --` containing `-R` a `.uc` destination. The upstream runner uses
template mode by default. The gate checks extraction and routing.

The unterminated template comment must emit the two recorded diagnostics
on that exact fixture and produce no successful-file row. The other
fixtures must produce exactly one successful-file row and zero
diagnostics each. Any failed CodeQL phase fails the job.

To refresh the pin, inspect the upstream diff and runner format, select
the intended cases, and record the new commit, tree, blob and raw and
staged byte digests. Review the expected extraction outcomes from source
before running the gate. Run **Draft direct RPC release gate** and
inspect the reported fixture paths, route receipt and diagnostic rows.
When adding multi-case files, define how case ordinals, args and
expectations map to the staged files and give each a distinct identity.
Record the source reason and expected behavior for any known gap.
