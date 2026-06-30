# Klaim — Denial Shield

An **explainable pre-submission claim denial-risk scorer + grounded appeal
agent** for UAE health insurance claims. It catches the documented denial
categories — expired pre-auth, coding mismatches, eligibility gaps, missing
documentation, timely-filing breaches, duplicates — *before* a claim is sent,
and auto-drafts a fact-grounded appeal preview for each rejection code. Built
as a targeted outreach demo for **Klaim** (Abu Dhabi AI healthcare-fintech).

> **The pitch in one line:** *"UAE insurers now run AI-based claim validation
> and denials are climbing — providers report 80% of revenue stuck in pending
> claims. I built a pre-submission shield that scores denial risk against the
> actual DHA/DOH rejection categories and catches 70% of at-risk value before
> it's ever submitted — plus an appeal agent that only cites facts on file,
> never invents a clinical justification."*

---

## Why this project exists (the problem — researched, not assumed)

UAE health insurers (regulated by **DHA**, **DOH**, **MOHAP**) increasingly run
**AI-based claim validation systems**, and denials are rising as a direct
result — providers report **~80% of revenue sitting stuck in pending/denied
claims** ([Escrow Healthcare](https://escrow-healthcare.com/why-insurance-claim-denials-are-increasing-in-2026-and-how-uae-clinics-can-prevent-them/),
[MENA Fintech Association](https://mena-fintech.org/news/insurance-denials-meet-their-match-in-ai-powered-appeals/)).

This isn't random — the denial reasons are **published, enumerable rules**:
*"coding errors, missing documentation, and authorization issues are the most
common reasons for claim denials in the UAE… authorization-related denials
have increased significantly."* DHA rules even require insurers to issue a
detailed **Explanation of Benefits with a specific rejection code** for every
denial. So the rules are knowable in advance — providers just don't have a
systematic way to check a claim against them *before* submitting.

**Klaim's own business** ($26M raised, founded by Karim Dakki & Ahmad Ghafour)
already compresses the claims cycle from 60–90 days to 24 hours and helps
providers fight denials after the fact. The natural complement is catching the
*avoidable* denials **before** a claim is even sent — fewer round-trips, less
revenue stuck, less appeal volume in the first place.

---

## How it works — two parts, one rule-set

### 1. Denial Shield (`denial_model.py`) — pre-submission scoring

Each check mirrors a real, named DHA/DOH-style denial category, with the
exact rejection code a payer's EOB would use:

| Code | Category | Trigger |
|---|---|---|
| `AUTH-001` | Missing pre-authorization | category requires it, none on file — structural |
| `AUTH-EXP` | Stale pre-authorization | issued too long before submission — fixable |
| `ELIG-001` | Eligibility lapse | patient not covered on date of service — structural |
| `TFL-001` / `TFL-WARN` | Timely filing | submitted past / near the insurer's deadline |
| `COD-001` | ICD-CPT mismatch | diagnosis doesn't justify the procedure code |
| `DOC-001` | Missing documentation | severity scales with claim value |
| `DUP-001` | Duplicate submission | same patient + CPT + date already filed |

Decisions: **SUBMIT** (clean) / **FIX_FIRST** (a specific, fixable gap — don't
burn a submission attempt) / **HOLD** (structural — escalate, don't submit).

### 2. Appeal Agent (`appeal_agent.py`) — grounded appeal preview

For every finding, it answers: *if this exact issue causes a payer denial,
what appeal could Klaim auto-draft?* It is **strictly grounded** — it may only
cite facts that exist on the claim record (a real pre-auth date, real
documentation, the real submission timeline). If no fact on file resolves the
denial code, it says so explicitly instead of fabricating a justification —
the same guardrail discipline as my [careem-support-resolver](https://github.com/MONISMALIK1)
agent.

```
claim ─► denial_model (7 checks) ─► SUBMIT / FIX_FIRST / HOLD ─┬─► rejection codes
                                                                └─► appeal_agent ─► grounded preview
                                                                      (or "can't appeal from facts on file")
```

---

## Run it (zero dependencies — pure Python 3.10+)

```bash
cd klaim-denial-shield
python3 main.py
```

Headline on the synthetic batch:

```
Scored 12 claims (AED 66,500 total): 3 SUBMIT · 4 FIX_FIRST · 5 HOLD
AED at risk caught BEFORE submission: AED 46,450 (70% of batch value)
```

A claim with two findings — one appealable, one not (the agent's honesty is
the point):

```
[CLM-1009] AXA Gulf / specialist_referral · AED 650.00 → HOLD
   [AUTH-EXP] Pre-authorization is 38 days old (>30d) — likely expired...
   [TFL-001] Submitted 35 days after date of service (>30d timely-filing window)...
   -> IF DENIED on AUTH-EXP, auto-appeal ready: Grounded in: a valid prior
      authorization on file (issued 2026-05-02) covering this service.
   -> IF DENIED on TFL-001, NO appeal possible yet: No fact on file resolves
      TFL-001 — escalate to obtain the missing item first, then appeal.
```

A real prior auth rescues the AUTH-EXP code; nothing on file rescues a genuine
timely-filing breach — the agent doesn't pretend otherwise.

---

## Using real data instead of the sample

The sample is synthetic. The model takes a `list[Claim]` built from fields a
clinic's PMS/RCM system already has — point it at a real export and nothing
else changes:

```python
from denial_model import Claim, assess
from appeal_agent import draft_appeals_for_claim
a = assess(Claim(id="...", patient_id="...", payer="Daman", category="surgery",
    icd10_code="K35.80", cpt_code="44970", claim_amount_aed=12500,
    date_of_service="2026-06-01", submission_date="2026-06-08",
    has_preauth=True, preauth_date="2026-05-28", patient_eligible_on_dos=True,
    documentation_complete=True, icd_cpt_compatible=True, is_duplicate_submission=False))
print(a.decision, [f.code for f in a.findings])
print(draft_appeals_for_claim(a.claim, a.findings))
```

---

## The 90-second demo script (for the Loom)

1. **Frame the problem (15s):** "UAE insurers run AI claim validation now, and
   denials are climbing — 80% of provider revenue is stuck pending."
2. **Show the headline (15s):** "It scored 12 claims and caught AED 46k of
   at-risk value — 70% of the batch — before a single claim left the building."
3. **Show the structural vs fixable split (25s):** "AUTH-001 (no pre-auth at
   all) is structural — submitting wastes a cycle. AUTH-EXP (a stale pre-auth)
   is fixable — revalidate and go. The model tells you which is which."
4. **Show the grounded appeal (20s):** "And if a claim does get denied, it
   auto-drafts the appeal — but only from real facts on file. No invented
   clinical justification, ever."
5. **Close (10s):** "Same rejection-code rule-set powers both the pre-submission
   catch and the appeal agent. I'd love to build the real version with you."

---

## Who to approach & how

**Company: Klaim** (Abu Dhabi, AI healthcare-fintech, $26M raised).

- **Who:** founders **Karim Dakki** and **Ahmad Ghafour**, or the **Head of AI/ML**
  — this is a small, AI-native team where a working prototype DM lands.
- **How:** a short LinkedIn DM + a 90-sec Loom of `main.py`. Frame it as
  *"a complement to what you already built"*, not a critique.

---

## Honest limitations (say these before they ask — it builds credibility)

- **Data is synthetic.** Real thresholds (timely-filing days, pre-auth validity
  windows) vary by payer and need calibration against actual payer contracts.
- **The rule-set is a representative subset**, not the full DHA/DOH/MOHAP
  adjudication manual — those run to hundreds of pages of coding edits and
  payer-specific rules.
- **ICD-CPT compatibility is a boolean stub here.** Production needs a real
  medical-necessity edit table (DHA's coding manuals) or a coder-validated model.
- **The appeal agent only previews from pre-submission findings.** A real
  production version also needs to ingest the payer's actual EOB/denial letter
  post-submission — this prototype simulates that moment using the same
  rejection codes, but doesn't parse real EOB documents (yet).
- **It's a transparent rules layer, on purpose.** The denial categories are
  published, enumerable adjudication rules — exactly the case where a rules
  engine is the right *first* version, and it labels the data a learned model
  would later train on.
