"""
Klaim — Denial Shield: an explainable pre-submission claim denial-risk scorer.

THE MECHANIC THIS SOLVES
UAE health insurers (regulated by DHA/DOH/MOHAP) now run AI-based claim
validation systems, and denials are rising as a result. Providers report
~80% of their revenue sitting stuck in pending/denied claims. The most common
denial reasons are well documented and structural, not random: expired or
missing pre-authorization, ICD-10/CPT coding errors, eligibility/coverage
gaps, missing supporting documentation, and breaching the insurer's timely-
filing deadline. DHA rules require every denial to carry a specific rejection
code in the Explanation of Benefits (EOB) — denials are not a mystery, they
are a known, enumerable rule-set that providers keep tripping on anyway.

WHAT THIS DOES
For each claim, BEFORE submission, it scores denial risk against the actual
DHA/DOH-style rejection categories and returns:
    SUBMIT       -> low risk, send as-is
    FIX_FIRST    -> a SPECIFIC, fixable gap found — fix it, then resubmit
    HOLD         -> a structural problem (no auth, no eligibility) that
                    submission cannot fix; escalate instead of burning a
                    submission attempt
Each decision carries the same DHA-style rejection-code language a payer
would use, so the clinic's billing team can act on it immediately and a denied
claim's eventual EOB code is no surprise.

Why a transparent rule-set and not a black-box risk model (yet)? The denial
reasons are PUBLISHED, ENUMERABLE adjudication rules (DHA/DOH coding +
adjudication manuals), not a hidden pattern to be mined — so a rules engine
IS the correct, defensible first version. A learned model trained on real
accept/deny outcomes is the natural successor; this layer also produces the
labelled training data for it.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta

# --------------------------------------------------------------------------
# Thresholds & DHA-aligned constants (the one place a billing/RCM team tunes
# this). Timely-filing and adjudication windows are DHA's own published cycle.
# --------------------------------------------------------------------------
TIMELY_FILING_DAYS = 30          # insurer submission deadline from date of service (typical)
ADJUDICATION_CYCLE_DAYS = 141    # DHA's full claim adjudication cycle
PREAUTH_VALID_DAYS = 30          # a pre-auth issued too long ago is stale for many payers
HIGH_VALUE_AED = 5000            # above this, missing documentation is a harder block
DUPLICATE_WINDOW_DAYS = 60

# Procedure categories that ALWAYS require prior authorization under DHA/DOH rules.
PREAUTH_REQUIRED_CATEGORIES = {"surgery", "imaging_advanced", "inpatient", "specialist_referral"}


@dataclass
class Claim:
    """One outbound claim, shaped from what a clinic's PMS/RCM system already
    has: service details, coding, auth status, payer + patient eligibility."""
    id: str
    patient_id: str
    payer: str
    category: str                    # "consultation"|"surgery"|"imaging_advanced"|"inpatient"|...
    icd10_code: str
    cpt_code: str
    claim_amount_aed: float
    date_of_service: str              # ISO date
    submission_date: str              # ISO date
    has_preauth: bool
    preauth_date: str | None          # ISO date the pre-auth was issued, or None
    patient_eligible_on_dos: bool     # was coverage active on the date of service?
    documentation_complete: bool      # clinical notes / supporting docs attached
    icd_cpt_compatible: bool          # does the diagnosis justify the procedure code?
    is_duplicate_submission: bool     # same patient+CPT+DOS already submitted

    @property
    def days_to_submit(self) -> int:
        dos = date.fromisoformat(self.date_of_service)
        sub = date.fromisoformat(self.submission_date)
        return (sub - dos).days

    @property
    def preauth_age_days(self) -> int | None:
        if not self.preauth_date:
            return None
        return (date.fromisoformat(self.submission_date) - date.fromisoformat(self.preauth_date)).days

    @property
    def requires_preauth(self) -> bool:
        return self.category in PREAUTH_REQUIRED_CATEGORIES


@dataclass
class Finding:
    code: str                 # DHA-style short rejection code, e.g. "AUTH-EXP"
    severity: str              # "hold" | "fix" | "info"
    message: str


@dataclass
class Assessment:
    claim: Claim
    decision: str = "SUBMIT"   # SUBMIT | FIX_FIRST | HOLD
    findings: list[Finding] = field(default_factory=list)

    @property
    def at_risk_aed(self) -> float:
        return self.claim.claim_amount_aed if self.decision != "SUBMIT" else 0.0


# --------------------------------------------------------------------------
# Checks — each mirrors a real, named DHA/DOH-style denial category.
# --------------------------------------------------------------------------
def _check_eligibility(c: Claim) -> Finding | None:
    if not c.patient_eligible_on_dos:
        return Finding("ELIG-001", "hold",
                       "Patient was NOT eligible/covered on the date of service — "
                       "this is a structural denial; submission cannot fix it.")
    return None


def _check_preauth(c: Claim) -> Finding | None:
    if not c.requires_preauth:
        return None
    if not c.has_preauth:
        return Finding("AUTH-001", "hold",
                       f"'{c.category}' requires prior authorization and none is on "
                       f"file — DHA/DOH adjudication will reject this outright.")
    age = c.preauth_age_days
    if age is not None and age > PREAUTH_VALID_DAYS:
        return Finding("AUTH-EXP", "fix",
                       f"Pre-authorization is {age} days old (>{PREAUTH_VALID_DAYS}d) — "
                       f"likely expired; re-validate with the payer before submitting.")
    return None


def _check_timely_filing(c: Claim) -> Finding | None:
    d = c.days_to_submit
    if d > TIMELY_FILING_DAYS:
        return Finding("TFL-001", "hold",
                       f"Submitted {d} days after date of service "
                       f"(>{TIMELY_FILING_DAYS}d timely-filing window) — payer will reject "
                       f"on timeliness regardless of clinical merit.")
    if d > TIMELY_FILING_DAYS - 5:
        return Finding("TFL-WARN", "fix",
                       f"Submitted {d} days after service — within {TIMELY_FILING_DAYS - d} "
                       f"days of breaching the timely-filing deadline. Submit now.")
    return None


def _check_coding(c: Claim) -> Finding | None:
    if not c.icd_cpt_compatible:
        return Finding("COD-001", "fix",
                       f"ICD-10 {c.icd10_code} does not clearly justify CPT {c.cpt_code} "
                       f"(medical-necessity mismatch) — a common DHA coding-edit rejection. "
                       f"Confirm the diagnosis code or add supporting documentation.")
    return None


def _check_documentation(c: Claim) -> Finding | None:
    if not c.documentation_complete:
        sev = "hold" if c.claim_amount_aed >= HIGH_VALUE_AED else "fix"
        return Finding("DOC-001", sev,
                       f"Supporting clinical documentation is incomplete"
                       f"{' on a high-value claim' if sev == 'hold' else ''} — "
                       f"attach notes/results before submitting.")
    return None


def _check_duplicate(c: Claim) -> Finding | None:
    if c.is_duplicate_submission:
        return Finding("DUP-001", "hold",
                       "Same patient + CPT + date of service already submitted — "
                       "a duplicate claim is an automatic rejection.")
    return None


_CHECKS = (_check_eligibility, _check_preauth, _check_timely_filing,
           _check_coding, _check_documentation, _check_duplicate)


def _decide(findings: list[Finding]) -> str:
    if any(f.severity == "hold" for f in findings):
        return "HOLD"
    if any(f.severity == "fix" for f in findings):
        return "FIX_FIRST"
    return "SUBMIT"


def assess(c: Claim) -> Assessment:
    findings = [f for fn in _CHECKS if (f := fn(c)) is not None]
    return Assessment(claim=c, decision=_decide(findings), findings=findings)


def assess_all(claims: list[Claim]) -> list[Assessment]:
    return [assess(c) for c in claims]
