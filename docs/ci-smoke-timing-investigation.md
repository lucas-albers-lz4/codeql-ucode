# CI smoke timing investigation (#183)

## Disposition

Keep the required aggregate smoke serial and unchanged for now. The timings
identify expensive work, but the available measurements do not establish a
safe, equivalent optimization. In particular, the two comparable hosted runs
vary substantially despite identical source trees, and the local candidate was
interrupted and is not comparable to its serial baseline. No speedup or
coverage reduction is claimed. Issue [#183](https://github.com/lucas-albers-lz4/codeql-ucode/issues/183)
remains open pending review and required CI.

## Comparable hosted aggregate runs

Both runs instrumented each smoke and the relevant setup phases. They used
CodeQL CLI 2.27.4 and recorded the same GitHub Actions image, `ubuntu-26.04`,
release `ubuntu26/20261122.9`. The source trees are identical: the second run
is a merge commit whose tree matches the first run's tree (the comparison
commits share their parent). These are two observations on hosted runners,
not repeated trials on a controlled machine.

| Run | Checked-out revision | Aggregate smoke step | Slowest smokes |
| --- | --- | ---: | --- |
| [46208968554](https://github.com/lucas-albers-lz4/codeql-ucode/actions/runs/46208968554) | `b46fea2328b40bb5a1edc57593ad850f931fc0b7` | 7,083 s (1:58:03) | UCI commit 1,991 s; setlocaltime 557 s; backend declarations 511 s |
| [46218958677](https://github.com/lucas-albers-lz4/codeql-ucode/actions/runs/46218958677) | `10a6f7cf367f5207d683740e76fc7f7c15e5f214` | 5,351 s (1:29:11) | UCI commit 1,512 s; setlocaltime 529 s; backend declarations 385 s |

Each run passed all 69 instrumented smoke intervals. The UCI commit smoke was
the largest in both. Its 479-second difference and the 1,732-second aggregate
difference show material run-to-run variance; they do not demonstrate a code
speedup because the source trees are the same. The hosted image release is
recorded, but the workflow does not pin or report the underlying host's
contention or allocation. Setup before the aggregate step also varied (427 s
versus 267 s), including snapshot checking, toolchain setup, grammar clone and
CLI installation.

## UCI command breakdown

Merged [PR #187](https://github.com/lucas-albers-lz4/codeql-ucode/pull/187)
added command-level timing to the UCI commit smoke without changing its
commands or query logic. Hosted run
[46219525912](https://github.com/lucas-albers-lz4/codeql-ucode/actions/runs/46219525912)
used revision `deb327ef8e24faad8365f4d1a093e8a5da9cff2c` and the same recorded
Ubuntu image release. The smoke reported 1,997 s total. Eight mutation query
runs account for 1,535.56 s of query evaluation:

| Mutant query | Query evaluation |
| --- | ---: |
| `mutant_module` | 181.06 s |
| `mutant_alias` | 186.33 s |
| `mutant_optional-member` | 184.15 s |
| `mutant_optional-call` | 292.37 s |
| `mutant_diagnostic` | 136.85 s |
| `mutant_owner` | 185.69 s |
| `mutant_cardinality` | 187.83 s |
| `mutant_receiver-write` | 181.26 s |

The largest of these was `mutant_optional-call`. These are individual
`codeql query run` elapsed times; they do not separate compilation from
evaluation. Resolver, non-mutant query, decode and other smoke work contributes
to the 1,997-second smoke total. This is one instrumented hosted sample, not an
optimization comparison.

## Candidate assessment

- **Parallel execution: no-go on the current evidence.** The aggregate runner
  shares mutable CodeQL databases, caches and receipt-writing state across
  smokes. Parallelizing it would require explicit isolation and a reviewed
  concurrency contract. A separate local two-worker UCI candidate was not
  executed: the latest conservative host memory estimate was 7.24 GiB and a
  second sample was 7.528 GiB, below its 8 GiB preflight threshold. Scratch
  review also found unresolved cleanup, pinning, worker-preflight bypass,
  output-schema, cache/artifact accounting and timeout-boundary issues. The
  candidate runner therefore remains unapproved and no expensive query was
  launched.
- **Combined-query local observation: inconclusive.** One combined-query
  attempt ended after 1,405.209 s with exit 130. The retained standalone serial
  full resolve/query/decode baseline was 1,041.946 s. The attempt is not an
  equivalent completed comparison: it was interrupted, used a different query
  form, and did not establish result equivalence. Cache behavior and database
  growth also differed (the combined database grew to about 29 GiB; standalone
  runs retained about 9 MiB of query database growth). Do not infer a speedup
  or slowdown from these figures.
- **Reuse or removal of work: not established.** The timing breakdown alone
  cannot show that a smoke or query is redundant. All required positive and
  negative controls remain in place.

## Next steps

Keep the sequential workflow and preserve all current checks. If parallelism is
revisited, first review an isolated runner with pinned inputs, separate worker
databases/caches/outputs, exact multiset comparison, signal-safe process-group
cleanup, a verified CodeQL version, resource accounting, and a live memory
sample above the threshold. Then run a fresh bounded comparison with the same
inputs and report the full resolve-to-decode interval as well as each query
cost. For hosted timing, gather more exact-tree-identical samples before
attributing differences to a change.

The hosted runs are reproducible through the run log command
`gh run view <run-id> --repo lucas-albers-lz4/codeql-ucode --log` and the
instrumentation in [PR #185](https://github.com/lucas-albers-lz4/codeql-ucode/pull/185)
and [PR #187](https://github.com/lucas-albers-lz4/codeql-ucode/pull/187).
The local interrupted attempt and candidate-review packet remain in scratch
storage rather than repository history; their figures and review findings are
operator observations, not independently reproducible repository evidence.
