# Trust Router v0

A four-artifact GitHub bundle that encodes **only the two governance fields
that REPEAT** across the Agent Change Permit corpus — computed, not asserted —
and turns them into a runtime merge gate that works on **any repo tier**.

Kanban: `t_c43799dc` · upstream: `t_d14b8f1a` (Forced-route field on next 3 permits)

## Why these two fields (and only these two)

The card's trigger is *"when two repeated fields appear, encode only those
fields."* Tallying the `field` / `gate_field` on every permit in the corpus
(v1 asks `t_5c0f0f56` + v2 permits `t_d14b8f1a`):

| field | occurrences | native enforcement |
|---|---|---|
| `grading_independent_of_actor` | **×3** (v1#2, v1#5, v2#1) | a required **status check** |
| `authority` | **×3** (v1#6, v1#8, v2#2) | a required **reviewer** |
| scope | ×2 | (different boundary; not branch protection) |
| premise | ×2 | (pre-commit collection gate; not branch protection) |
| evidence | ×1 | — |

The two top-repeated fields, `grading_independent_of_actor` and `authority`,
are exactly the pair the upstream permit isolated as sharing **one root native
gap**: on a free-tier private `main`,

```
$ gh api repos/<owner>/<repo>/branches/main/protection
{"message":"Upgrade to GitHub Pro or make this repository public ...","status":"403"}
```

so neither field can be made a *required* branch-protection rule — they survive
only as reviewer goodwill. (Reproduced live against `hellofrommorgan/more-life`
during this build.) `scope`/`premise` also repeat but at different boundaries
with non-branch-protection enforcement, so per *"encode only those fields"* they
are deliberately **out of scope** for v0 — and `FORBIDDEN`, which they drive, is
never emitted.

Trust Router v0 re-homes those two gates into a **portable CI status check** that
grades them mechanically, independent of the host's branch-protection tier.

## The four artifacts (the card's spec)

| # | Artifact | Path | Encodes |
|---|---|---|---|
| 1 | **GitHub PR template** | `.github/PULL_REQUEST_TEMPLATE/agent_change.md` | the form authors fill: the two fields + rollback block |
| 2 | **Routing label** | emitted by the workflow → `trust-router/{autonomous-pass,skim-review,mandatory-review,blocked-for-spec}` | the route the two fields produce |
| 3 | **Action status** | `.github/workflows/trust-router.yml` → `.github/trust-router/route.py` | the runtime gate: required status check |
| 4 | **Rollback block** | the `rollback_*` lines in the template, enforced as a merge precondition by `route.py` | reversibility before route |

## How it routes (board vocab, `t_a392f4a8`)

```
rollback block unfilled / body malformed -> BLOCKED-FOR-SPEC  (fail-closed, red)
both fields' gates met                   -> AUTONOMOUS-PASS   (green)
exactly one met                          -> SKIM-REVIEW       (red in strict)
neither met                              -> MANDATORY-REVIEW  (red)
```

- **`grading_independent_of_actor`** clears only when `grading_evidence` cites a
  URL (CI run / external artifact) **or** a non-author `@handle` — "I ran it
  locally" does not clear it (the grade must not depend on the actor).
- **`authority`** clears only when `authority_named_approver` is a `@handle` that
  is **not** the PR author (git authorship is never approval).

## Two modes (the 403 escape hatch)

Set repo variable `TRUST_ROUTER_MODE`:

- **`strict`** (default) — the check is red unless `AUTONOMOUS-PASS`. Add
  `Trust Router / gate` as a **required status check** wherever branch protection
  is available. This is the native enforcement the two fields were missing.
- **`advisory`** — the check is always green; the route survives as a **label**
  only. Use on free-tier private `main` where the required-check path returns 403
  — you still get the routing signal, just not a hard block.

## Install

Copy the `.github/` tree into the target repo root:

```
cp -r bundle/.github/ /path/to/repo/.github/
```

Then (where branch protection is available) add `Trust Router / gate` as a
required status check on the protected branch. On free-tier private repos, set
`TRUST_ROUTER_MODE=advisory` and rely on the label + reviewer discipline.

## Verify locally

```
python3 fixtures/run_tests.py        # 13/13 — every route + both modes + the CI code paths
python3 bundle/.github/trust-router/route.py \
    --body-file bundle/.github/PULL_REQUEST_TEMPLATE/agent_change.md \
    --author octocat --mode strict   # verbatim unfilled template -> BLOCKED-FOR-SPEC, exit 1
```

`route.py` is stdlib-only (no deps); the workflow is `actionlint`-clean.

## Scope / honesty

This is a **mechanical pre-classifier**, not a policy authority. It encodes two
fields Morgan's own rulings made repeat; it does not decide that those rulings
are *correct* policy. The routes are the router's classification — a human still
ratifies the convention and may add the required-status-check wiring. `v0` covers
two fields; `scope`, `premise`, `evidence` and the `FORBIDDEN` route are future
work, intentionally excluded so this bundle does exactly what the card asked and
no more.
