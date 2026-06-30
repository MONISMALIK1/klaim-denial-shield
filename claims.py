"""
Synthetic outbound claims for the Denial Shield demo, covering the documented
UAE/DHA denial categories: expired/missing pre-auth, ICD-CPT mismatch,
eligibility lapse, missing documentation, timely-filing breach, duplicates —
plus clean claims so the model is shown NOT over-flagging good submissions.

The model takes a list[Claim]; point it at a real PMS/RCM export and nothing
else changes.
"""
from denial_model import Claim

CLAIMS = [
    # 1. Clean consultation, no pre-auth needed, submitted promptly -> SUBMIT.
    Claim("CLM-1001", "PAT-501", "Daman", "consultation", "J06.9", "99213",
          350.0, "2026-06-10", "2026-06-12",
          has_preauth=False, preauth_date=None, patient_eligible_on_dos=True,
          documentation_complete=True, icd_cpt_compatible=True, is_duplicate_submission=False),

    # 2. Surgery with a CURRENT pre-auth, everything clean -> SUBMIT.
    Claim("CLM-1002", "PAT-502", "Daman", "surgery", "K35.80", "44970",
          12500.0, "2026-06-01", "2026-06-08",
          has_preauth=True, preauth_date="2026-05-28", patient_eligible_on_dos=True,
          documentation_complete=True, icd_cpt_compatible=True, is_duplicate_submission=False),

    # 3. Surgery with NO pre-auth at all -> HOLD (structural, AUTH-001).
    Claim("CLM-1003", "PAT-503", "AXA Gulf", "surgery", "K80.20", "47562",
          9800.0, "2026-06-05", "2026-06-09",
          has_preauth=False, preauth_date=None, patient_eligible_on_dos=True,
          documentation_complete=True, icd_cpt_compatible=True, is_duplicate_submission=False),

    # 4. Advanced imaging, pre-auth EXPIRED (issued 45 days before submission) -> FIX_FIRST.
    Claim("CLM-1004", "PAT-504", "Daman", "imaging_advanced", "M51.26", "72148",
          2100.0, "2026-05-20", "2026-06-15",
          has_preauth=True, preauth_date="2026-04-30", patient_eligible_on_dos=True,
          documentation_complete=True, icd_cpt_compatible=True, is_duplicate_submission=False),

    # 5. Patient NOT eligible on date of service -> HOLD (ELIG-001, structural).
    Claim("CLM-1005", "PAT-505", "Oman Insurance", "consultation", "E11.9", "99214",
          420.0, "2026-06-11", "2026-06-13",
          has_preauth=False, preauth_date=None, patient_eligible_on_dos=False,
          documentation_complete=True, icd_cpt_compatible=True, is_duplicate_submission=False),

    # 6. ICD-CPT mismatch (procedure not justified by diagnosis) -> FIX_FIRST (COD-001).
    Claim("CLM-1006", "PAT-506", "AXA Gulf", "consultation", "J00", "29881",
          1800.0, "2026-06-09", "2026-06-11",
          has_preauth=False, preauth_date=None, patient_eligible_on_dos=True,
          documentation_complete=True, icd_cpt_compatible=False, is_duplicate_submission=False),

    # 7. Missing documentation on a HIGH-value claim -> HOLD (DOC-001, high severity).
    Claim("CLM-1007", "PAT-507", "Daman", "inpatient", "I21.9", "99223",
          18500.0, "2026-06-03", "2026-06-10",
          has_preauth=True, preauth_date="2026-06-01", patient_eligible_on_dos=True,
          documentation_complete=False, icd_cpt_compatible=True, is_duplicate_submission=False),

    # 8. Missing documentation on a LOW-value claim -> FIX_FIRST (DOC-001, soft).
    Claim("CLM-1008", "PAT-508", "Oman Insurance", "consultation", "M54.5", "99213",
          280.0, "2026-06-12", "2026-06-13",
          has_preauth=False, preauth_date=None, patient_eligible_on_dos=True,
          documentation_complete=False, icd_cpt_compatible=True, is_duplicate_submission=False),

    # 9. Submitted 35 days post-service -> HOLD (TFL-001, breached timely filing).
    Claim("CLM-1009", "PAT-509", "AXA Gulf", "specialist_referral", "M17.11", "20610",
          650.0, "2026-05-05", "2026-06-09",
          has_preauth=True, preauth_date="2026-05-02", patient_eligible_on_dos=True,
          documentation_complete=True, icd_cpt_compatible=True, is_duplicate_submission=False),

    # 10. Submitted 27 days post-service -> FIX_FIRST (TFL-WARN, close to the line).
    Claim("CLM-1010", "PAT-510", "Daman", "consultation", "R07.9", "99214",
          400.0, "2026-05-15", "2026-06-11",
          has_preauth=False, preauth_date=None, patient_eligible_on_dos=True,
          documentation_complete=True, icd_cpt_compatible=True, is_duplicate_submission=False),

    # 11. Duplicate of an earlier submission -> HOLD (DUP-001).
    Claim("CLM-1011", "PAT-502", "Daman", "surgery", "K35.80", "44970",
          12500.0, "2026-06-01", "2026-06-14",
          has_preauth=True, preauth_date="2026-05-28", patient_eligible_on_dos=True,
          documentation_complete=True, icd_cpt_compatible=True, is_duplicate_submission=True),

    # 12. Inpatient, fully clean, recent pre-auth -> SUBMIT.
    Claim("CLM-1012", "PAT-512", "AXA Gulf", "inpatient", "O80", "59400",
          7200.0, "2026-06-13", "2026-06-14",
          has_preauth=True, preauth_date="2026-06-12", patient_eligible_on_dos=True,
          documentation_complete=True, icd_cpt_compatible=True, is_duplicate_submission=False),
]
