# Evidence Isolation and Snapshot Contract

Load for re-audit, independent closure, external facts, or multi-cycle work.

## Authority

| Level | Content | Treatment |
|---|---|---|
| L1 | user decisions, frozen scope, authorized acceptance | fact |
| L2 | current-snapshot evidence verified by the auditor | fact |
| L3 | auditor finding tied to a snapshot | diagnosis to recheck |
| L4 | modifier report or candidate closure | claim only |

Repetition or summarization never promotes L3 or L4.

## Blind audit and reconciliation

An audit that can grant closure receives current raw artifacts, applicable
rules, frozen charter, gate, risk profile, snapshot, and a minimal source-bound
L1 view of current user decisions and concern acceptances. Do not seed it with
finding identities, historical counts, old reports, modifier prose, expected
answers, or candidate verdicts.

A blind audit runs on the complete evidence surface: every authoritative
contract store, applicable rules, and the frozen artifact set, not the whole
repository. Its open-ended duty includes detecting boundary-freezing defects,
because a boundary under suspicion cannot validate itself. Classify what it
finds outside the frozen boundary as a boundary or impact-surface definition
defect, then route it normally: a missed closure member follows the
expansion-repair authority contract in remediation; an out-of-closure
independent deliverable is `DECISION REQUIRED`. Discovery never authorizes a
repair by itself.

Freeze the blind result, then reconcile prior finding identities on the same
unchanged snapshot. If the snapshot changes, discard the verdict as readiness
evidence. Under `design-plan-convergence-loop`, retain only discovery-lineage
completion and certify the repaired snapshot; do not restart blind discovery
unless the artifact generation changes.

When isolated agent context exists, use it for the initial and final audits,
not for every lens. If it does not exist, remove history from the audit input
and disclose that independence was approximated rather than guaranteed.

An initial full audit completes its frozen coverage inventory before handing
findings to remediation. Do not stop after the first discovered batch. Record
each required partition as `NOT_STARTED`, `IN_PROGRESS`, `DONE`, `ROUTED`, or
`UNVERIFIED` so elapsed time cannot masquerade as completeness.

A new `BLOCKER` or `REQUIRED` discovered after the initial audit must name the
violated frozen contract, reachable counterexample, current-gate ownership,
minimum correction, whether the repair introduced it, and why the initial or
impact boundary did not expose it. Severity still follows current evidence:
never downgrade a proved current-gate problem because the auditor cannot explain
the earlier miss. If the contract, counterexample, or gate ownership is not
proved, route the claim normally. Under `design-plan-convergence-loop`, route a
proved missed boundary to `COVERAGE_ESCAPE` and re-saturate the affected DIRECT
roots and shared semantic resources; start new blind discovery only when that
changes the artifact generation. Otherwise invalidate saturation and reopen the
affected mandatory partition or the full standalone audit before remediation.

## Active state versus history

Keep only:

```text
mode, gate, risk profile, charter, current snapshot
frozen decisions and unresolved decisions
active BLOCKER and REQUIRED findings with closure contracts
independently closed finding identities
accepted concerns
active watch, next-stage, and out-of-scope routes
last mutation and audit snapshots
```

Archive old reports, superseded snapshots, rejected approaches, and modifier
explanations outside the default context. Do not create a repository ledger
unless authorized. During compaction, retain current raw-state identities, not
the modifier's narrative.

## Snapshot

Record sorted normalized boundary paths, PRESENT/MISSING state, byte SHA-256,
applicable rule/profile hashes, external revision identity when used, boundary
version, target gate, and artifact generation.

Git HEAD alone is insufficient because dirty, untracked, missing, non-Git, rule,
or profile changes may alter the review. Bind every finding, repair handoff, and
verdict to its source snapshot.

## Audit frequency

- One initial full-boundary audit.
- If it is clean and unchanged, it is final.
- After mutation, exact diff plus complete affected decision chain, siblings, removed semantics, and new mechanisms.
- One blind final audit on a stable standalone repaired snapshot, run over the
  complete evidence surface as defined under "Blind audit and reconciliation".
- Under `design-plan-convergence-loop`, use one final blind discovery per
  artifact generation followed by mandatory closed-world certification. Reuse
  a complete zero-blocking blind synthesis only on its unchanged snapshot;
  later root-preserving mutations require a fresh whole-artifact consistency
  scan but do not restart blind discovery.

Upgrade an intermediate review to full after boundary, charter, Non-Goal, gate,
risk profile, rule, plan generation, unexpected path, key mechanism,
high-severity root cause, or external revision changes.

Repeating an audit on an unchanged snapshot without new evidence adds no
assurance.
