# CI smoke timing investigation (#183)

## Disposition

The hosted workflow uses isolated UCI and remaining-smoke shards plus a
snapshot job, with a fail-closed `m3-m4-smoke` aggregate. The no-argument
local runner stays serial. The earlier #183 timing investigation and its
no-change decision are historical; see the pilot evidence below for the later
hosted split. Issue [#183](https://github.com/lucas-albers-lz4/codeql-ucode/issues/183)
closed after the reviewed investigation and hosted CI.

## Comparable hosted aggregate runs

Both runs instrumented each smoke and the relevant setup phases. They used
CodeQL CLI 2.27.4 and recorded the same GitHub Actions image, `ubuntu-26.04`,
version `20261122.9.1` (release `ubuntu26/20261122.9`). For a pull-request run,
the workflow event head and the commit checked out by Actions are different:
the first run's event head is the PR commit, while Actions checked out the PR
merge commit. The second run checked out the main-branch merge commit created
when #185 merged. These distinct commits have the same tree. The first worker
reported Azure `centralus`; the second reported AWS `us-east-1`. These are two
observations on hosted runners in different clouds and regions, not repeated
trials on a controlled machine.

| Run | Event | Event head | Checked-out commit (tree) | Aggregate smoke step | Slowest smokes |
| --- | --- | --- | --- | ---: | --- |
| [46208968554](https://github.com/lucas-albers-lz4/codeql-ucode/actions/runs/46208968554) | Pull request #185 | `b46fea2328b40bb5a1edc57593ad850f931fc0b7` | `a44ed7041971b51ae927ced03eba19091ffa73b9` (`c27050e9fe4f56e863d12b9a7c772155f53a0d2e`) | 7,083 s (1:58:03) | UCI commit 1,991 s; setlocaltime 557 s; backend declarations 511 s |
| [46218958677](https://github.com/lucas-albers-lz4/codeql-ucode/actions/runs/46218958677) | Push to main | `10a6f7cf367f5207d683740e76fc7f7c15e5f214` | `10a6f7cf367f5207d683740e76fc7f7c15e5f214` (`c27050e9fe4f56e863d12b9a7c772155f53a0d2e`) | 5,351 s (1:29:11) | UCI commit 1,512 s; setlocaltime 529 s; backend declarations 385 s |

Each run passed 69 timing records: 67 smoke wrappers and two setup phases
(CodeQL CLI check and shared pack installation). The nested extractor-pack
build inside M3 was not separately timed in these runs; PR #185's M3 wrapper
includes it only when the pack is absent. The UCI commit smoke was
the largest in both. Its 479-second difference and the 1,732-second aggregate
difference show material run-to-run variance; they do not demonstrate a code
speedup because the source trees are the same. The workflow does not pin or
report the underlying host's contention or allocation. Setup before the
aggregate step also varied (427 s versus 267 s), including snapshot checking,
toolchain setup, grammar clone and CLI installation.

## UCI command breakdown

Merged [PR #187](https://github.com/lucas-albers-lz4/codeql-ucode/pull/187)
added command-level timing to the UCI commit smoke without changing its
commands or query logic. Hosted run
[46219525912](https://github.com/lucas-albers-lz4/codeql-ucode/actions/runs/46219525912)
was a pull-request event for #187 with event head
`deb327ef8e24faad8365f4d1a093e8a5da9cff2c`. Actions checked out merge commit
`0ff521a58272d0ed70cee1ee834836c601cb4c5a`, whose first parent is main commit
`10a6f7cf367f5207d683740e76fc7f7c15e5f214` and whose tree is
`b446bf15cf3fd539271396c3b2e693820a96cca5`. It used the same recorded Ubuntu
image version. The smoke reported 1,997 s total. Eight mutation query runs
account for 1,535.56 s:

| Mutant query | `codeql query run` elapsed |
| --- | ---: |
| `mutant_module` | 181.06 s |
| `mutant_alias` | 186.33 s |
| `mutant_optional-member` | 184.15 s |
| `mutant_optional-call` | 292.37 s |
| `mutant_diagnostic` | 136.85 s |
| `mutant_owner` | 185.69 s |
| `mutant_cardinality` | 187.83 s |
| `mutant_receiver-write` | 181.26 s |

The largest of these was `mutant_optional-call`. Each value measures the full
`codeql query run` command, including any compilation and setup performed by
that command; it does not isolate evaluator time. Resolver, non-mutant query,
decode and other smoke work contributes to the 1,997-second smoke total. This
is one instrumented hosted sample, not an optimization comparison.

## Candidate assessment

- **Parameter-node / parameter-position extraction reuse: no change.** The
  wrapper times were 55/37 seconds in run 46208968554 and 39/28 seconds in run
  46218958677. Each hosted log shows one extractor-pack build inside M3 before
  these smokes; both parameter smokes use that already-built executable pack.
  There is no duplicate pack build between them, so these timings support no
  build-reuse saving claim. The scripts use the same fixture inventory and
  include options, but their wrapper totals do not isolate extraction cost.
  Any potential extraction reuse is unmeasured and would need route,
  diagnostics and full-output equivalence checks. Keep both smoke invocations.
- **Backend declarations / setlocaltime extraction reuse: no change.** Both
  use the same luci fixture bytes, but the backend smoke selects it with a glob
  include and setlocaltime uses a literal include. Their temporary roots differ
  and they exercise substantially different controls and independent output
  oracles. Matching fixture bytes alone does not establish equivalent routing,
  diagnostics or complete outputs. There is no evidence that sharing their
  extraction would preserve either contract, so retain both. A low-cost future
  measurement can separately time each nested extractor-pack build and the
  extraction stages before considering any reuse; no security claim follows
  from these timing observations.

- **Local parallel execution: historical no-go.** The aggregate runner
  shares mutable CodeQL databases, caches and receipt-writing state across
  smokes. Parallelizing it would require explicit isolation and a reviewed
  concurrency contract. A separate local two-worker UCI candidate was not
  executed: the latest conservative host memory estimate was 7.24 GiB and a
  second sample was 7.528 GiB, below its 8 GiB preflight threshold. Scratch
  review also found unresolved cleanup, pinning, worker-preflight bypass,
  output-schema, cache/artifact accounting and timeout-boundary issues. The
  candidate runner therefore remains unapproved and no expensive query was
  launched.
- **Combined-query local observation: inconclusive.** One combined query-run
  command ended after 1,405.209 s with exit 130. The retained standalone serial
  full resolve/query/decode baseline was 1,041.946 s. The attempt is not an
  equivalent completed comparison: it was interrupted, used a different query
  form, and did not establish result equivalence. Cache behavior and final
  database sizes also differed. Do not infer a speedup or slowdown from these
  figures. The standalone database was about 8 MiB
  before the run and 9 MiB afterward; that final-size observation is not a
  measured 1 MiB growth value. The combined database reached about 29 GiB.
- **Reuse or removal of work: not established.** The timing breakdown alone
  cannot show that a smoke or query is redundant. All existing positive and negative controls remain in place.

## Historical next steps from #183

At that point the recommendation was to keep the sequential workflow and preserve all current checks. If local parallelism is
revisited, first review an isolated runner with pinned inputs, separate worker
databases/caches/outputs, exact multiset comparison, signal-safe process-group
cleanup, a verified CodeQL version, resource accounting, and a live memory
sample above the threshold. Then run a fresh bounded comparison with the same
inputs and report the full resolve-to-decode interval as well as each query
cost. For hosted timing, gather more exact-tree-identical samples before
attributing differences to a change.

The hosted runs' logs can be retrieved and inspected with
`gh run view <run-id> --repo lucas-albers-lz4/codeql-ucode --log`; this does
not make the original hosted runs reproducible. The `TIMING END` and
`UCI_COMMAND_TIMING` records in those logs provide the measurements above.
[`scripts/ci-smoke-timings.py`](../scripts/ci-smoke-timings.py) estimates
earlier runs from banner gaps; it does not parse these timing records. The
instrumentation changes are in
[PR #185](https://github.com/lucas-albers-lz4/codeql-ucode/pull/185) and
[PR #187](https://github.com/lucas-albers-lz4/codeql-ucode/pull/187).
The local interrupted attempt and candidate-review packet remain in scratch
storage rather than repository history; their figures and review findings are
operator observations, not independently reproducible repository evidence.

## Hosted isolation pilot

The pilot retained the serial job and added two isolated smoke jobs and a
snapshot job, activated only by workflow dispatch. One smoke job runs the complete UCI commit wrapper; the other
runs the remaining wrappers in serial order, including M3 before M4. Each
smoke job checks the explicit inventory before execution and independently
installs packs and builds its extractor. The aggregate accepts only success
from all three jobs. Its name is not evidence of branch protection; the serial
job remained in place during the assessment.

Each job records its event SHA, pull-request head SHA, actual checkout SHA and
checkout tree. A pull-request checkout can be a synthetic merge: compare all
job checkouts and trees and record the check-run head separately before calling
runs equivalent. Compare several matched same-tree serial and pilot runs,
including setup and queue times, before drawing a speed conclusion. Adding the pilot alone did not establish a speedup or coverage change.

### Historical trial procedure

After the pilot branch is pushed, dispatch `QL smoke` with the branch ref using
`gh workflow run ql-smoke.yml --ref <pilot-branch>`. Dispatch again for each
matched trial; do not move the branch between trials. Record the branch head
before each dispatch and the run ID. The serial and pilot jobs run in the same
workflow execution. Verify that every recorded event SHA and checkout SHA equals
the intended branch commit, and that every checkout tree matches, before
comparing elapsed times. A dispatch resolves a ref at run creation; it does not
pin future dispatches if the branch moves. Reject a run with mismatched or
missing provenance rather than treating it as equivalent. During the pilot, pull-request events ran only the serial job. The pilot
aggregate was experimental; its name did not establish branch protection.

## Hosted cutover

The serial and dispatch-only pilot described above are historical. The hosted
workflow now runs the UCI shard, the remaining smoke shard, and snapshot tests
on push to main, pull requests, and manual dispatch. The `m3-m4-smoke` job
requires all three to succeed. Each shard retains an isolated runner and the
no-argument local smoke runner remains serial. New smoke wrappers must be
classified in the checked inventory before either shard will run. This change
does not establish that branch protection requires the check.

### Observations and limits

In [trial 46282819702](https://github.com/lucas-albers-lz4/codeql-ucode/actions/runs/46282819702), all jobs checked out commit `9f856796d4ea79a09a8ccb7c3c87012cece205e6` and tree `3461e549ed8867a25789c7369a78ba034f33b069`. The split aggregate completed 3,879 seconds after dispatch; the serial job completed after 5,682 seconds. An independent audit found the same 67 wrappers in the respective runs and checked the UCI controls and snapshot tests. Total runner-job time increased from 5,678 to 6,344 seconds. Workers used different regions. This is one matched pair, not a guarantee of a typical reduction.

In the second matched [trial 46282830557](https://github.com/lucas-albers-lz4/codeql-ucode/actions/runs/46282830557), the serial job completed in 7,520 seconds and the split aggregate in 5,518 seconds, a 2,002-second (26.62%) reduction. The independent audit confirmed the same checkout and tree and the same 67 smoke wrappers and controls. Summed runner-job time was 7,516 seconds for serial and 7,589 seconds for the split, an increase of 73 seconds. The split aggregate took 27m19s longer than in the first trial despite the same checkout and image. Its critical worker used Azure westus2, the UCI worker centralus, and the serial worker eastus. The two trials started six seconds apart, used different workers and had unobserved contention; these observations are not a controlled estimate of future performance.

The pilot comparisons covered 67 wrappers. The integrated cutover adds the analysis-kind inventory smoke, bringing the roster to 68; the resulting candidate requires its own exact-head hosted validation.

The separate synthetic [hosted control](https://github.com/lucas-albers-lz4/codeql-ucode/actions/runs/46283839587) observed aggregate success for successful jobs and failure for failure and skipped job results. It did not inject a failure into the real CodeQL smokes. In [cancellation control 46293085855](https://github.com/lucas-albers-lz4/codeql-ucode/actions/runs/46293085855), fixture commit `af21f79` cancelled the UCI job while the other and snapshot jobs succeeded; the unchanged aggregate ran and failed with `Pilot job did not succeed: cancelled`. The overall workflow conclusion was cancelled, not failure. The [superseding run](https://github.com/lucas-albers-lz4/codeql-ucode/actions/runs/46293117852) succeeded for all three jobs and the aggregate. This observes a job-level cancellation, not every possible whole-workflow cancellation scenario. Local controls also exercise missing results.
