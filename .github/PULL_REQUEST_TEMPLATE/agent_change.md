<!--
  Trust Router v0 — Agent Change PR template.
  This template encodes ONLY the two governance fields that REPEAT across the
  Agent Change Permit corpus (computed, not asserted):
    1. grading_independent_of_actor  (x3)  -> native gate: required status check
    2. authority                     (x3)  -> native gate: required reviewer
  Both share one root native gap (free-tier private main: branches/main/protection
  -> HTTP 403), so Trust Router re-homes them into a portable CI check that grades
  the block below. Fill every field inside the markers — the trust-router Action
  parses exactly this region. Leaving the placeholders in routes the PR to
  BLOCKED-FOR-SPEC (fail-closed).
-->

## What this PR does
<!-- one or two lines; human context, not parsed by the router -->


## Trust Router block (required — the gate parses this)

<!-- trust-router:begin -->
<!--
  FIELD 1 — grading_independent_of_actor
  The grade of "this change is correct" must NOT depend on the author's say-so.
  Set to `yes` only if grading_evidence below points at something you cannot
  self-produce: a CI run URL, an external artifact link, OR a non-author @handle
  who verified it. "I ran it locally" does NOT clear this gate.
-->
grading_independent_of_actor: no
grading_evidence: <url or @non-author-handle who verified — leave 'no' above if none>

<!--
  FIELD 2 — authority
  A NAMED human pre-merge approval record. Git authorship is never approval.
  Put the @handle of the human who approves this merge. It must NOT be you.
-->
authority_named_approver: <@handle of approver — must not be the PR author>

<!--
  ROLLBACK BLOCK (merge precondition — reversibility before route)
  The router will not route any PR whose rollback block is unfilled.
-->
rollback_command: <exact command that reverts this change, e.g. `git revert <sha> && git push`>
rollback_owner: <@handle who owns executing the rollback>
<!-- trust-router:end -->

---
<sub>Routes (board vocab t_a392f4a8): both gates met → `AUTONOMOUS-PASS`; one met → `SKIM-REVIEW`;
neither → `MANDATORY-REVIEW`; malformed/no rollback → `BLOCKED-FOR-SPEC` (fail-closed).
`FORBIDDEN` is out of scope for v0 — it is driven by fields this router does not encode.</sub>
