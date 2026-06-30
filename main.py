"""
Run Denial Shield over the synthetic claim batch and print:
  1. a headline — submit-clean rate, AED at risk caught pre-submission
  2. the per-claim ledger (decision, DHA-style rejection codes)
  3. the explained "why" for every non-clean claim
  4. for HOLD/FIX_FIRST claims, the grounded appeal draft (or an honest
     "can't appeal from facts on file" answer)

    python3 main.py
"""
from claims import CLAIMS
from denial_model import assess_all
from appeal_agent import draft_appeals_for_claim

TAG = {"SUBMIT": "SUBMIT   ", "FIX_FIRST": "FIX_FIRST", "HOLD": "HOLD     "}


def main() -> None:
    results = assess_all(CLAIMS)
    n = len(results)
    counts = {d: sum(r.decision == d for r in results) for d in TAG}
    at_risk = sum(r.at_risk_aed for r in results)
    total = sum(r.claim.claim_amount_aed for r in results)

    print("=" * 82)
    print("Klaim · Denial Shield — pre-submission claim denial-risk scoring")
    print("=" * 82)
    print(f"Scored {n} claims (AED {total:,.0f} total): "
          f"{counts['SUBMIT']} SUBMIT · {counts['FIX_FIRST']} FIX_FIRST · {counts['HOLD']} HOLD")
    print(f"AED at risk caught BEFORE submission: AED {at_risk:,.0f} "
          f"({at_risk/total:.0%} of batch value)")
    print("=" * 82)

    print(f"\n{'ID':<10}{'DECISION':<11}{'AMOUNT':>10}  {'CODES':<22}PAYER / CATEGORY")
    print("-" * 82)
    for r in results:
        c = r.claim
        codes = ",".join(f.code for f in r.findings) or "-"
        print(f"{c.id:<10}{TAG[r.decision]:<11}{c.claim_amount_aed:>9,.0f}  "
              f"{codes:<22}{c.payer} / {c.category}")

    print("\n" + "=" * 82)
    print("WHY — every claim that isn't a clean SUBMIT, plus the appeal PREVIEW")
    print("(same rejection codes a payer's EOB would use, so this is what Klaim")
    print(" would auto-draft the moment a real denial with this code lands)")
    print("=" * 82)
    order = {"HOLD": 0, "FIX_FIRST": 1}
    for r in sorted([x for x in results if x.decision != "SUBMIT"],
                    key=lambda x: order[x.decision]):
        c = r.claim
        print(f"\n[{c.id}] {c.payer} / {c.category} · AED {c.claim_amount_aed:,.2f} "
              f"→ {r.decision}")
        for f in r.findings:
            print(f"   [{f.code}] {f.message}")

        for draft in draft_appeals_for_claim(c, r.findings):
            if draft.can_appeal:
                print(f"   -> IF DENIED on {draft.rejection_code}, auto-appeal ready: {draft.reason}")
            else:
                print(f"   -> IF DENIED on {draft.rejection_code}, NO appeal possible yet: {draft.reason}")

    # Show one full letter so the output proves the agent, not just the score.
    sample = next(r for r in results if r.decision == "FIX_FIRST"
                  and any(draft_appeals_for_claim(r.claim, r.findings)))
    sample_draft = next(d for d in draft_appeals_for_claim(sample.claim, sample.findings) if d.can_appeal)
    print("\n" + "=" * 82)
    print(f"SAMPLE AUTO-DRAFTED APPEAL — {sample.claim.id} / {sample_draft.rejection_code}")
    print("(what ships to the payer the moment this claim is actually denied)")
    print("=" * 82)
    print(sample_draft.letter)
    print()


if __name__ == "__main__":
    main()
