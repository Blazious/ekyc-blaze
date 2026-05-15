export type ReviewCase = {
  id: string
  applicant: string
  submittedAt: string
  riskBand: "high" | "medium" | "low"
  reason: string
  score: number
  status: "pending" | "approved" | "rejected"
  notes: string[]
}

export const mockReviewCases: ReviewCase[] = [
  {
    id: "MR-1042",
    applicant: "Amina Hassan",
    submittedAt: "2026-04-19 08:14",
    riskBand: "high",
    reason: "Face match below threshold and shared device detected.",
    score: 43,
    status: "pending",
    notes: ["Manual selfie review required", "Request alternate proof of residence"]
  },
  {
    id: "MR-1041",
    applicant: "Brian Mwangi",
    submittedAt: "2026-04-19 07:41",
    riskBand: "medium",
    reason: "M-Pesa name mismatch with otherwise strong signals.",
    score: 67,
    status: "pending",
    notes: ["Cross-check OCR surname spelling", "Call applicant if mismatch persists"]
  },
  {
    id: "MR-1038",
    applicant: "Lilian Njeri",
    submittedAt: "2026-04-18 18:20",
    riskBand: "low",
    reason: "OTP retries exceeded but all document checks passed.",
    score: 78,
    status: "approved",
    notes: ["Approved after phone callback confirmation"]
  }
]
