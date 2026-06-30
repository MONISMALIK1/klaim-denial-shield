"""
Klaim — Appeal Agent: a grounded appeal-letter drafter for denied claims.

THE PROBLEM
Once a claim IS denied (despite Denial Shield's best pre-submission catch),
someone still has to write the appeal — citing the payer's exact denial code,
the specific clinical/administrative fact that resolves it, and nothing else.
A generic template appeal gets re-denied; a hallucinated clinical claim is
fraud risk. The agent's only job is to assemble the TRUE facts already on the
claim into the right shape for the payer's adjudication rules — never invent.

GROUNDING RULE (the same guardrail pattern as my careem-support-resolver):
the agent may only reference facts present on the Claim/Appeal objects. It
never invents a clinical justification, a document that wasn't attached, or a
pre-auth that doesn't exist. If the facts on file don't actually resolve the
denial reason, the agent says so explicitly instead of drafting a letter that
would mislead the payer.

This is a template-based grounded generator — the same seam used elsewhere in
this portfolio where a real LLM would plug in to add fluency, NOT facts: the
facts are decided here, in code; the LLM (if wired in) would only rephrase
them. See README "Honest limitations".
"""
from __future__ import annotations

from dataclasses import dataclass

from denial_model import Claim, Finding


@dataclass
class AppealDraft:
    claim_id: str
    rejection_code: str
    can_appeal: bool
    letter: str
    reason: str   # why we can/can't appeal — shown alongside the letter


# Maps a Denial Shield finding code -> (is this appealable from facts on file?,
# the fact to cite if so). This is the only place "what counts as evidence"
# is decided — auditable and tunable, same as the scoring thresholds.
def _resolve_evidence(c: Claim, code: str) -> tuple[bool, str]:
    if code == "AUTH-EXP" and c.has_preauth:
        return True, (f"a valid prior authorization on file (issued "
                      f"{c.preauth_date}) covering this {c.category} service")
    if code == "COD-001" and c.icd_cpt_compatible:
        # Only reachable if the underlying data was corrected since the flag —
        # included for completeness; the agent re-checks, it doesn't assume.
        return True, f"ICD-10 {c.icd10_code} clinically supports CPT {c.cpt_code} per coding guidance"
    if code == "TFL-WARN":
        return True, f"the claim was submitted {c.days_to_submit} days post-service, within the filing window"
    if code == "DOC-001" and c.documentation_complete:
        return True, "complete supporting clinical documentation is attached to this submission"
    return False, ""


def draft_appeal(claim: Claim, finding: Finding) -> AppealDraft:
    """Draft an appeal for ONE denial finding. Returns can_appeal=False (and
    no fabricated letter) if the facts on file don't actually resolve it —
    that is a real, useful answer: it tells the billing team what to FIX
    rather than what to assert."""
    has_evidence, fact = _resolve_evidence(claim, finding.code)

    if not has_evidence:
        return AppealDraft(
            claim_id=claim.id, rejection_code=finding.code, can_appeal=False,
            letter="",
            reason=(f"No fact on file resolves {finding.code} — "
                    f"drafting an appeal would assert something not in the record. "
                    f"Escalate to obtain the missing item first, then appeal."),
        )

    letter = (
        f"RE: Appeal of Claim {claim.id} — Rejection Code {finding.code}\n"
        f"Patient: {claim.patient_id}  |  Payer: {claim.payer}  |  "
        f"Date of Service: {claim.date_of_service}\n\n"
        f"We respectfully appeal the denial of the above claim under rejection "
        f"code {finding.code}.\n\n"
        f"Grounds for appeal: the claim record includes {fact}, which directly "
        f"addresses the basis for denial. We request reassessment and "
        f"reimbursement of AED {claim.claim_amount_aed:,.2f} per the original "
        f"submission (CPT {claim.cpt_code}, ICD-10 {claim.icd10_code}).\n\n"
        f"Supporting documentation is available on request."
    )
    return AppealDraft(claim_id=claim.id, rejection_code=finding.code,
                       can_appeal=True, letter=letter,
                       reason=f"Grounded in: {fact}.")


def draft_appeals_for_claim(claim: Claim, findings: list[Finding]) -> list[AppealDraft]:
    """One claim can carry multiple findings; draft (or decline) per finding —
    appeals are filed per rejection code, matching how payers adjudicate them."""
    return [draft_appeal(claim, f) for f in findings if f.severity in ("hold", "fix")]
