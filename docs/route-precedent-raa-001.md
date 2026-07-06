# RAA-001 route precedent — the two-clean-instances trial (docs only)

This note records, as documentation, the one low-risk repeated agent action
class the Athena governance corpus is grounded on, and the trial that would earn
it a faster (but never absent) human route.

## The class

**RAA-001** — an agent PR that changes behavior AND edits the tests encoding
that intent, in ONE PR, in ONE repo Morgan owns, under ONE named directory.

## Current route

**REQUIRED (mandatory-per-merge-human)** — a named human reads the full merge
diff on every instance.

## The trial (what this note is precedent for)

Over a bounded set of in-scope instances, if each one clears the Trust Router
gate green (an independent grade + a named non-author approver + a filled
rollback block), would the owner authorize a **REQUIRED → SKIM** downgrade for
this exact class — acking each future merge on the receipt + intent block alone,
never re-reading the full diff? A faster human, not no human.

- **Two clean instances** of this class now exist as gate-green PRs in this
  sandbox (this PR is the second).
- The authorization itself is **reserved to the repo owner** — this note poses
  the precedent; it does not grant a route. `owner_verdict` stays null.

## Why this is safe to record as docs

This file is documentation only — no behavior, no test-intent, no config. It is
`git revert`-ible with zero blast radius, and it ships nothing to any consumer.
