#!/usr/bin/env python3
"""Trust Router v0 — the two-field gate (stdlib only).

Encodes ONLY the two governance fields that REPEAT across the Agent Change
Permit corpus (v1 asks t_5c0f0f56 + v2 permits t_d14b8f1a), computed not
asserted:

  field 1  grading_independent_of_actor  (x3: v1#2, v1#5, v2#1)
           native enforcement = a required STATUS CHECK on the protected branch
  field 2  authority                      (x3: v1#6, v1#8, v2#2)
           native enforcement = a required REVIEWER on the protected branch

Both fields share ONE root native gap surfaced by t_d14b8f1a: on a free-tier
private `main`, `gh api .../branches/main/protection` returns HTTP 403, so
neither gate can be made a *required* branch-protection rule — they survive
only as reviewer goodwill. Trust Router v0 re-homes those two gates into a
PORTABLE CI status check that runs on any repo tier: it parses the PR body
(filled via the PR template), grades the two fields MECHANICALLY (so the
grade is independent of the actor even where branch protection is 403), emits
a route label, and — in strict mode — fails closed unless both gates are met.

This single module is the substance behind three of the four bundle artifacts:
  * Action status  -> .github/workflows/trust-router.yml calls route.py
  * routing label  -> route.py prints `route` -> the workflow applies the label
  * rollback block -> route.py treats a filled rollback block as a merge precondition
The fourth (the PR template) is the human-facing form route.py parses.

Routes produced by the TWO fields (board vocab, t_a392f4a8):
  both gates met            -> AUTONOMOUS-PASS   (green check)
  exactly one gate met      -> SKIM-REVIEW       (red in strict; label carries why)
  neither gate met          -> MANDATORY-REVIEW  (red)
  malformed / no rollback   -> BLOCKED-FOR-SPEC  (red, fail-closed)
FORBIDDEN is intentionally OUT OF SCOPE for v0: it is driven by the `premise`/
`scope` fields, which this router deliberately does NOT encode (the card says
"encode ONLY those [two repeated] fields").

Usage:
  route.py --body-file pr_body.md --author octocat [--mode strict|advisory] [--json]
  route.py --body-file pr_body.md --author octocat --github-output "$GITHUB_OUTPUT"

Exit code (strict mode, the default): 0 iff route == AUTONOMOUS-PASS; else 1.
Exit code (advisory mode): always 0 (the route is reported + labeled, never blocks).
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass, field as dc_field
from pathlib import Path

BEGIN = "<!-- trust-router:begin -->"
END = "<!-- trust-router:end -->"

# Board-canonical routes (t_a392f4a8); v0 emits the first four. FORBIDDEN is
# reachable only via fields this router does not encode, so it is never emitted.
ROUTE_AUTONOMOUS = "AUTONOMOUS-PASS"
ROUTE_SKIM = "SKIM-REVIEW"
ROUTE_MANDATORY = "MANDATORY-REVIEW"
ROUTE_BLOCKED = "BLOCKED-FOR-SPEC"

LABEL = {
    ROUTE_AUTONOMOUS: "trust-router/autonomous-pass",
    ROUTE_SKIM: "trust-router/skim-review",
    ROUTE_MANDATORY: "trust-router/mandatory-review",
    ROUTE_BLOCKED: "trust-router/blocked-for-spec",
}

_HANDLE = re.compile(r"@([A-Za-z0-9](?:[A-Za-z0-9-]{0,37}[A-Za-z0-9])?)")
_URL = re.compile(r"https?://\S+")


@dataclass
class Gate:
    name: str
    met: bool
    reason: str


@dataclass
class Verdict:
    route: str
    grading: Gate
    authority: Gate
    rollback_ok: bool
    rollback_reason: str
    reasons: list = dc_field(default_factory=list)

    @property
    def label(self) -> str:
        return LABEL[self.route]

    def as_dict(self) -> dict:
        return {
            "route": self.route,
            "label": LABEL[self.route],
            "grading_independent_of_actor": {"met": self.grading.met, "why": self.grading.reason},
            "authority": {"met": self.authority.met, "why": self.authority.reason},
            "rollback_block_present": {"ok": self.rollback_ok, "why": self.rollback_reason},
            "reasons": self.reasons,
        }


def extract_region(body: str) -> str | None:
    """Return the text strictly between the trust-router markers, or None."""
    i = body.find(BEGIN)
    j = body.find(END)
    if i == -1 or j == -1 or j <= i:
        return None
    return body[i + len(BEGIN):j]


def parse_kv(region: str) -> dict:
    """Parse `key: value` lines in the region (stdlib only; no YAML dep).

    Lines that are blank, HTML comments, or markdown headings/bullets are
    skipped. Keys are lowercased; the first colon splits key from value.
    """
    out: dict[str, str] = {}
    for raw in region.splitlines():
        line = raw.strip()
        if not line or line.startswith("<!--") or line.startswith("#"):
            continue
        # tolerate a leading markdown bullet "- key: value"
        line = re.sub(r"^[-*]\s+", "", line)
        if ":" not in line:
            continue
        k, v = line.split(":", 1)
        k = k.strip().lower().replace(" ", "_")
        out[k] = v.strip()
    return out


def _is_filled(v: str) -> bool:
    """A value counts as filled only if it is non-empty and not a placeholder.

    Structural rule (GitHub PR-template convention): a value wholly wrapped in
    angle brackets `<...>` is a fill-me-in slot, hence UNFILLED — this catches
    every placeholder the shipped template emits without enumerating them. A
    real backticked command like `git revert <sha>` is NOT caught (it starts
    with a backtick, not `<`), so inline `<sha>` tokens stay legal.
    """
    if not v:
        return False
    s = v.strip()
    if s.startswith("<") and s.endswith(">"):
        return False
    low = s.lower().strip("`").strip()
    placeholders = {
        "", "none", "n/a", "na", "tbd", "todo", "...", "xxx",
        "@handle", "@handle-of-approver", "@github-handle",
        "url-or-description", "exact-revert-command", "owner-handle",
    }
    return low not in placeholders


def grade_grading(kv: dict, author: str) -> Gate:
    """field 1 — grading_independent_of_actor.

    Mechanically independent grading requires:
      (a) grading_independent_of_actor: yes, AND
      (b) grading_evidence cites something the AUTHOR cannot self-produce —
          a URL (CI run / external artifact) OR a named @handle that is not
          the PR author. A bare 'I ran it locally' does NOT clear the gate.
    This is the whole point: the grade must not depend on the actor's say-so.
    """
    asserted = kv.get("grading_independent_of_actor", "").strip().lower() in {"yes", "true", "y", "x", "[x]"}
    evidence = kv.get("grading_evidence", "")
    if not asserted:
        return Gate("grading_independent_of_actor", False,
                    "author did not assert independent grading (field set to no/blank)")
    if not _is_filled(evidence):
        return Gate("grading_independent_of_actor", False,
                    "grading asserted but grading_evidence is empty/placeholder — nothing to skim")
    has_url = bool(_URL.search(evidence))
    handles = [h.lower() for h in _HANDLE.findall(evidence)]
    independent_handle = any(h != author.lower() for h in handles)
    if has_url or independent_handle:
        how = "URL evidence" if has_url else "named non-author grader"
        return Gate("grading_independent_of_actor", True,
                    f"independent grade present ({how})")
    return Gate("grading_independent_of_actor", False,
                "grading_evidence names no URL and no non-author grader — reads as self-grading")


def grade_authority(kv: dict, author: str) -> Gate:
    """field 2 — authority.

    A NAMED-human pre-merge approval record. Cleared only when
    authority_named_approver is a @handle that is NOT the PR author
    (git authorship is never approval — t_d14b8f1a / receipt anti-laundering).
    """
    approver = kv.get("authority_named_approver", "")
    if not _is_filled(approver):
        return Gate("authority", False, "no named approver (git authorship != approval)")
    handles = [h.lower() for h in _HANDLE.findall(approver)]
    if not handles:
        return Gate("authority", False, f"approver {approver!r} is not a @handle")
    if all(h == author.lower() for h in handles):
        return Gate("authority", False, f"named approver is the PR author (@{author}) — self-approval")
    named = next(h for h in handles if h != author.lower())
    return Gate("authority", True, f"named human approver @{named} (!= author @{author})")


def check_rollback(kv: dict) -> tuple[bool, str]:
    """rollback block — a merge precondition (reversibility before route)."""
    cmd = kv.get("rollback_command", "")
    owner = kv.get("rollback_owner", "")
    if not _is_filled(cmd):
        return False, "rollback_command empty/placeholder"
    if not _is_filled(owner):
        return False, "rollback_owner empty/placeholder"
    return True, f"rollback: `{cmd}` owned by {owner}"


def route_from_fields(grading: Gate, authority: Gate, rollback_ok: bool) -> str:
    if not rollback_ok:
        return ROUTE_BLOCKED
    if grading.met and authority.met:
        return ROUTE_AUTONOMOUS
    if grading.met or authority.met:
        return ROUTE_SKIM
    return ROUTE_MANDATORY


def evaluate(body: str, author: str) -> Verdict:
    region = extract_region(body)
    if region is None:
        g = Gate("grading_independent_of_actor", False, "no trust-router block in PR body")
        a = Gate("authority", False, "no trust-router block in PR body")
        return Verdict(ROUTE_BLOCKED, g, a, False,
                       "no trust-router block in PR body",
                       reasons=["fail-closed: PR body is missing the trust-router:begin/end block"])
    kv = parse_kv(region)
    grading = grade_grading(kv, author)
    authority = grade_authority(kv, author)
    rollback_ok, rb_reason = check_rollback(kv)
    route = route_from_fields(grading, authority, rollback_ok)
    reasons = [grading.reason, authority.reason, rb_reason]
    if route == ROUTE_AUTONOMOUS:
        reasons.append("both repeated fields satisfied -> mergeable without further human grading")
    elif route == ROUTE_SKIM:
        reasons.append("exactly one gate met -> a skim by the missing gate's owner is owed")
    elif route == ROUTE_MANDATORY:
        reasons.append("neither gate met -> full human review required before merge")
    else:
        reasons.append("fail-closed: rollback block missing -> cannot route until reversibility is recorded")
    return Verdict(route, grading, authority, rollback_ok, rb_reason, reasons)


def render_summary(v: Verdict, author: str, mode: str) -> str:
    tick = lambda b: "✅" if b else "❌"
    lines = [
        "## Trust Router v0 — two-field gate",
        "",
        f"**Route:** `{v.route}`  ·  **label:** `{LABEL[v.route]}`  ·  **mode:** {mode}",
        "",
        "| Repeated field | Native gate | Met |",
        "|---|---|---|",
        f"| `grading_independent_of_actor` | required status check | {tick(v.grading.met)} {v.grading.reason} |",
        f"| `authority` | required reviewer | {tick(v.authority.met)} {v.authority.reason} |",
        f"| `rollback_block` (precondition) | — | {tick(v.rollback_ok)} {v.rollback_reason} |",
        "",
    ]
    if v.route == ROUTE_AUTONOMOUS:
        lines.append("> Both repeated gates are mechanically satisfied. The grade is independent of "
                     "the author and a named human has approved — safe to merge under the router.")
    elif v.route == ROUTE_BLOCKED:
        lines.append("> Fail-closed: the PR body is missing or malformed. Fill the trust-router block "
                     "(it ships in the PR template) before this check can route.")
    else:
        missing = []
        if not v.grading.met:
            missing.append("an **independent grade** (CI run URL or a non-author verifier)")
        if not v.authority.met:
            missing.append("a **named human approver** (a @handle that is not the author)")
        lines.append("> Human action required before merge. Missing: " + "; ".join(missing) + ".")
    if mode == "advisory":
        lines.append("")
        lines.append("_advisory mode: this check reports the route as a label but does not block the "
                     "build — use where branch protection is unavailable (free-tier private main, "
                     "`branches/main/protection` → HTTP 403)._")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Trust Router v0 two-field gate")
    src = ap.add_mutually_exclusive_group(required=True)
    src.add_argument("--body-file", help="path to a file containing the PR body")
    src.add_argument("--body", help="PR body as a literal string")
    ap.add_argument("--author", required=True, help="PR author's GitHub handle (no @)")
    ap.add_argument("--mode", choices=["strict", "advisory"], default="strict",
                    help="strict (default): exit non-zero unless AUTONOMOUS-PASS. "
                         "advisory: always exit 0, route is reported+labeled only.")
    ap.add_argument("--json", action="store_true", help="print the verdict as JSON to stdout")
    ap.add_argument("--summary-file", help="write a markdown summary here (e.g. $GITHUB_STEP_SUMMARY)")
    ap.add_argument("--github-output", help="append route/label/exit_intent here (e.g. $GITHUB_OUTPUT)")
    args = ap.parse_args(argv)

    author = args.author.lstrip("@")
    body = Path(args.body_file).read_text(encoding="utf-8") if args.body_file else (args.body or "")
    v = evaluate(body, author)

    if args.json:
        print(json.dumps(v.as_dict(), indent=2))
    else:
        print(f"route={v.route} label={LABEL[v.route]} "
              f"grading={'met' if v.grading.met else 'unmet'} "
              f"authority={'met' if v.authority.met else 'unmet'} "
              f"rollback={'ok' if v.rollback_ok else 'missing'}")

    summary = render_summary(v, author, args.mode)
    if args.summary_file:
        with open(args.summary_file, "a", encoding="utf-8") as f:
            f.write(summary)
    if args.github_output:
        with open(args.github_output, "a", encoding="utf-8") as f:
            f.write(f"route={v.route}\n")
            f.write(f"label={LABEL[v.route]}\n")
            f.write(f"autonomous={'true' if v.route == ROUTE_AUTONOMOUS else 'false'}\n")

    passed = v.route == ROUTE_AUTONOMOUS
    if args.mode == "advisory":
        return 0
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
