"use client"

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import {
  LoaderCircle, LogOut, ShieldCheck, Sparkles,
  CheckCircle2, Clock, X, ChevronRight,
  FileText, AlertCircle, RotateCcw, History,
} from "lucide-react"
import { useRouter } from "next/navigation"
import Image from "next/image"
import { useMemo, useState, useEffect, useCallback, useSyncExternalStore } from "react"

import { apiGet, apiPost, apiPostForm } from "@/lib/api-client"
import { collectDeviceSignals } from "@/lib/device-signals"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Card, CardTitle } from "@/components/ui/card"
import { Input } from "@/components/ui/input"
import { LivenessStreamer } from "./liveness-streamer"

const ACTIVE_JOB_KEY = "face-matching-active-kyc-job"
const ACTIVE_JOB_EVENT = "active-kyc-job-change"

function subscribeActiveJobId(callback: () => void) {
  window.addEventListener("storage", callback)
  window.addEventListener(ACTIVE_JOB_EVENT, callback)

  return () => {
    window.removeEventListener("storage", callback)
    window.removeEventListener(ACTIVE_JOB_EVENT, callback)
  }
}

function getActiveJobIdSnapshot() {
  return window.localStorage.getItem(ACTIVE_JOB_KEY)
}

function getActiveJobIdServerSnapshot() {
  return null
}

function setStoredActiveJobId(value: string) {
  window.localStorage.setItem(ACTIVE_JOB_KEY, value)
  window.dispatchEvent(new Event(ACTIVE_JOB_EVENT))
}

function clearStoredActiveJobId() {
  window.localStorage.removeItem(ACTIVE_JOB_KEY)
  window.dispatchEvent(new Event(ACTIVE_JOB_EVENT))
}

/* ─── Types ───────────────────────────────────────────────────── */
type UserProfile = {
  user_id: string; email: string
  full_name: string | null; phone_number: string | null
}
type SignalSummary = {
  signal_type: string; status: string; score_awarded: number
  completed: boolean; details: string; result_data: Record<string, unknown>
}
type KycStatus = {
  kyc_job_id: string; status: string; signals_completed: number; signals_total: number
  email_sent: boolean; score: number | null; score_band: string | null
  completed_at: string | null; pdf_unlock_scheme: string | null
  ready_for_finalise: boolean; signals: SignalSummary[]
}
type KycJobSummary = {
  kyc_job_id: string; status: string; score: number | null; score_band: string | null
  signals_completed: number; signals_total: number
  created_at: string; completed_at: string | null
}

/* ─── Step meta ───────────────────────────────────────────────── */
// 0=start | 1=doc | 2=face | 3=mpesa | 4=otp | 5=device | 6=done
const STEP_META = [
  { label: "Get Started",      subtitle: "Select your document type"   },
  { label: "Document Scan",    subtitle: "Upload your ID / Passport"   },
  { label: "Face Match",       subtitle: "Upload a selfie to compare"  },
  { label: "M-Pesa Statement", subtitle: "Upload your financial PDF"   },
  { label: "OTP Verification", subtitle: "Confirm your email address"  },
  { label: "Device Trust",     subtitle: "Validate your device"        },
  { label: "All Done",         subtitle: "Verification complete"       },
]

/* ─── Animation helpers ───────────────────────────────────────── */
type IllState = "idle" | "processing" | "done"

function strk(s: IllState) {
  return s === "done" ? "#22c55e" : s === "processing" ? "#3b82f6" : "#94a3b8"
}

/* ─── SVG Illustrations ───────────────────────────────────────── */
function IdCardIllustration({ state }: { state: IllState }) {
  const c = strk(state)
  return (
    <div className="relative flex items-center justify-center w-52 h-36 mx-auto">
      {state === "processing" && (
        <div className="absolute inset-0 rounded-xl kyc-pulse" style={{ background: "rgba(59,130,246,0.07)", borderRadius: 12 }} />
      )}
      <svg viewBox="0 0 200 120" fill="none" className="w-full h-full drop-shadow-sm">
        <rect x="4" y="4" width="192" height="112" rx="12"
          fill={state === "done" ? "#f0fdf4" : "#f8fafc"} stroke={c} strokeWidth="2.5"
          className={state !== "idle" ? "kyc-draw" : ""}
          style={{ transition: "stroke 0.6s, fill 0.6s" }} />
        {/* chip */}
        <rect x="16" y="34" width="32" height="24" rx="5"
          fill={state === "done" ? "#bbf7d0" : "#e2e8f0"} stroke={c} strokeWidth="1.5" />
        <line x1="16" y1="43" x2="48" y2="43" stroke={c} strokeWidth="1" />
        <line x1="16" y1="52" x2="48" y2="52" stroke={c} strokeWidth="1" />
        <line x1="30" y1="34" x2="30" y2="58" stroke={c} strokeWidth="1" />
        {/* text bars */}
        <rect x="62" y="34" width="108" height="7" rx="3.5" fill={state === "done" ? "#86efac" : "#cbd5e1"} />
        <rect x="62" y="48" width="80"  height="6" rx="3"   fill={state === "done" ? "#86efac" : "#e2e8f0"} />
        <rect x="62" y="60" width="60"  height="5" rx="2.5" fill={state === "done" ? "#86efac" : "#e2e8f0"} />
        {/* mrz strip */}
        <rect x="16" y="84" width="168" height="22" rx="5" fill={state === "done" ? "#bbf7d0" : "#e2e8f0"} />
        <line x1="16" y1="94" x2="184" y2="94" stroke={c} strokeWidth="0.8" strokeDasharray="4 3" />
        <line x1="16" y1="100" x2="184" y2="100" stroke={c} strokeWidth="0.8" strokeDasharray="4 3" />
        {state === "done" && (
          <g className="kyc-bounce-in" style={{ transformOrigin: "168px 20px" }}>
            <circle cx="168" cy="20" r="14" fill="#22c55e" />
            <polyline points="161,20 165,25 175,14" stroke="white" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" />
          </g>
        )}
      </svg>
      {state === "processing" && (
        <div className="absolute left-4 right-4 h-0.5 bg-blue-400 opacity-80 rounded-full kyc-scan" style={{ top: "30%" }} />
      )}
    </div>
  )
}

function FaceIllustration({ state }: { state: IllState }) {
  const c = strk(state)
  return (
    <div className="relative flex items-center justify-center w-44 h-44 mx-auto">
      {state === "processing" && (
        <div className="absolute inset-0 rounded-full kyc-pulse" style={{ background: "rgba(59,130,246,0.07)" }} />
      )}
      <svg viewBox="0 0 140 140" fill="none" className="w-full h-full">
        {([[12,12],[12,28],[28,12]] as [number,number][]).map((_, i) => {
          const pts = [
            [[12,12],[12,28],[28,12]],
            [[128,12],[112,12],[128,28]],
            [[12,128],[12,112],[28,128]],
            [[128,128],[112,128],[128,112]],
          ]
          return <polyline key={i} points={pts[i].map(p=>p.join(",")).join(" ")} stroke={c} strokeWidth="3.5"
            strokeLinecap="round" strokeLinejoin="round"
            className={state !== "idle" ? "kyc-draw" : ""} style={{ transition: "stroke 0.6s" }} />
        })}
        <circle cx="70" cy="62" r="30" stroke={c} strokeWidth="2.5"
          className={state !== "idle" ? "kyc-draw" : ""}
          fill={state === "done" ? "#f0fdf4" : "#f8fafc"}
          style={{ transition: "stroke 0.6s, fill 0.6s" }} />
        <circle cx="59" cy="57" r="4" fill={state === "done" ? "#22c55e" : "#94a3b8"} style={{ transition: "fill 0.5s" }} />
        <circle cx="81" cy="57" r="4" fill={state === "done" ? "#22c55e" : "#94a3b8"} style={{ transition: "fill 0.5s" }} />
        <path d="M60 70 Q70 80 80 70" stroke={state === "done" ? "#22c55e" : "#94a3b8"}
          strokeWidth="2" strokeLinecap="round" fill="none" style={{ transition: "stroke 0.5s" }} />
        <path d="M26 118 Q70 96 114 118" stroke={c} strokeWidth="2" strokeLinecap="round" fill="none"
          style={{ transition: "stroke 0.6s" }} />
        {state === "done" && (
          <g className="kyc-bounce-in" style={{ transformOrigin: "114px 26px" }}>
            <circle cx="114" cy="26" r="14" fill="#22c55e" />
            <polyline points="107,26 112,31 121,20" stroke="white" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" />
          </g>
        )}
      </svg>
      {state === "processing" && (
        <div className="absolute left-10 right-10 h-0.5 bg-blue-400 opacity-70 rounded-full kyc-scan" style={{ top: "42%" }} />
      )}
    </div>
  )
}

function MPesaIllustration({ state }: { state: IllState }) {
  const c = strk(state)
  return (
    <div className="relative flex items-center justify-center w-56 h-40 mx-auto kyc-float">
      <svg viewBox="0 0 200 130" fill="none" className="w-full h-full">
        <rect x="4" y="4" width="192" height="122" rx="14"
          fill={state === "done" ? "#f0fdf4" : "#f8fafc"} stroke={c} strokeWidth="2.5"
          className={state !== "idle" ? "kyc-draw" : ""}
          style={{ transition: "stroke 0.5s, fill 0.5s" }} />
        <rect x="4" y="26" width="192" height="28" fill={state === "done" ? "#bbf7d0" : "#e2e8f0"} style={{ transition: "fill 0.5s" }} />
        {/* card number blocks */}
        {[28,64,100,136].map(x => (
          <rect key={x} x={x} y="72" width="24" height="12" rx="4" fill={state === "done" ? "#86efac" : "#cbd5e1"} style={{ transition: "fill 0.5s" }} />
        ))}
        {/* wifi waves */}
        <path d="M144 96 Q154 86 164 96" stroke={c} strokeWidth="2" strokeLinecap="round" fill="none"
          className={state === "processing" ? "kyc-bars" : ""} style={{ transition: "stroke 0.5s" }} />
        <path d="M138 103 Q154 84 170 103" stroke={c} strokeWidth="2" strokeLinecap="round" fill="none"
          className={state === "processing" ? "kyc-bars" : ""} style={{ animationDelay:"0.2s", transition: "stroke 0.5s" }} />
        <path d="M132 110 Q154 82 176 110" stroke={c} strokeWidth="1.5" strokeLinecap="round" fill="none"
          className={state === "processing" ? "kyc-bars" : ""} style={{ animationDelay:"0.4s", transition: "stroke 0.5s" }} />
        <rect x="28" y="100" width="60" height="8" rx="4" fill={state === "done" ? "#86efac" : "#e2e8f0"} style={{ transition: "fill 0.5s" }} />
        {state === "done" && (
          <g className="kyc-bounce-in" style={{ transformOrigin: "172px 20px" }}>
            <circle cx="172" cy="20" r="14" fill="#22c55e" />
            <polyline points="165,20 170,25 179,14" stroke="white" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" />
          </g>
        )}
      </svg>
    </div>
  )
}

function OTPIllustration({ state }: { state: IllState }) {
  const c = strk(state)
  const bubble = state === "done" ? "#22c55e" : state === "processing" ? "#3b82f6" : "#94a3b8"
  return (
    <div className="relative flex items-center justify-center w-36 h-56 mx-auto kyc-float">
      <svg viewBox="0 0 100 168" fill="none" className="w-full h-full">
        <rect x="14" y="4" width="72" height="136" rx="14"
          fill={state === "done" ? "#f0fdf4" : "#f8fafc"} stroke={c} strokeWidth="2.5"
          className={state !== "idle" ? "kyc-draw" : ""}
          style={{ transition: "stroke 0.5s, fill 0.5s" }} />
        <rect x="34" y="9" width="32" height="9" rx="4.5" fill={state === "done" ? "#bbf7d0" : "#e2e8f0"} style={{ transition: "fill 0.5s" }} />
        <rect x="20" y="24" width="60" height="98" rx="4" fill={state === "done" ? "#dcfce7" : "#f1f5f9"} style={{ transition: "fill 0.5s" }} />
        <rect x="27" y="46" width="46" height="32" rx="10" fill={bubble} style={{ transition: "fill 0.5s" }} />
        <polygon points="34,78 26,88 48,78" fill={bubble} style={{ transition: "fill 0.5s" }} />
        {[37,50,63].map((x,i) => (
          <circle key={x} cx={x} cy="62" r={state === "processing" ? "4" : "3"} fill="white"
            className={state === "processing" ? "kyc-bars" : ""}
            style={{ animationDelay:`${i*0.2}s`, transition:"r 0.3s", opacity: state === "idle" ? "0.6" : "1" }} />
        ))}
        <rect x="34" y="132" width="32" height="5" rx="2.5" fill={state === "done" ? "#86efac" : "#cbd5e1"} style={{ transition: "fill 0.5s" }} />
        {state === "done" && (
          <g className="kyc-bounce-in" style={{ transformOrigin: "80px 18px" }}>
            <circle cx="80" cy="18" r="14" fill="#22c55e" />
            <polyline points="73,18 78,23 87,12" stroke="white" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" />
          </g>
        )}
      </svg>
    </div>
  )
}

function DeviceIllustration({ state }: { state: IllState }) {
  const c = strk(state)
  return (
    <div className="relative flex items-center justify-center w-36 h-56 mx-auto kyc-float">
      {state === "processing" && (
        <div className="absolute left-1/2 -translate-x-1/2 kyc-pulse" style={{ top:"40%", width:80, height:80, borderRadius:"50%", background:"rgba(59,130,246,0.1)" }} />
      )}
      <svg viewBox="0 0 100 168" fill="none" className="w-full h-full">
        <rect x="10" y="4" width="80" height="160" rx="18"
          fill={state === "done" ? "#f0fdf4" : "#f8fafc"} stroke={c} strokeWidth="2.5"
          className={state !== "idle" ? "kyc-draw" : ""}
          style={{ transition: "stroke 0.5s, fill 0.5s" }} />
        <rect x="34" y="10" width="32" height="13" rx="6.5" fill={state === "done" ? "#86efac" : "#334155"} style={{ transition: "fill 0.5s" }} />
        <rect x="16" y="28" width="68" height="110" rx="5" fill={state === "done" ? "#dcfce7" : "#f1f5f9"} style={{ transition: "fill 0.5s" }} />
        {/* fingerprint arcs */}
        {[0,7,14,21,28].map((d,i) => (
          <ellipse key={i} cx="50" cy="83" rx={12+d} ry={8+d*0.65} stroke={c} strokeWidth="1.5" fill="none"
            className={state === "processing" ? "kyc-bars" : ""}
            style={{ animationDelay:`${i*0.15}s`, transition:"stroke 0.5s", opacity: state === "idle" ? 0.35 : 1 }} />
        ))}
        <circle cx="50" cy="83" r="3" fill={c} style={{ transition: "fill 0.5s" }} />
        <rect x="36" y="148" width="28" height="5" rx="2.5" fill={state === "done" ? "#86efac" : "#cbd5e1"} style={{ transition: "fill 0.5s" }} />
        {state === "done" && (
          <g className="kyc-bounce-in" style={{ transformOrigin: "84px 20px" }}>
            <circle cx="84" cy="20" r="14" fill="#22c55e" />
            <polyline points="77,20 82,25 91,14" stroke="white" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" />
          </g>
        )}
      </svg>
    </div>
  )
}



/* ─── Step progress strip ─────────────────────────────────────── */
function StepStrip({ current }: { current: number }) {
  return (
    <div className="flex items-center gap-1.5 mt-2">
      {Array.from({ length: 5 }).map((_, i) => (
        <div key={i} className={`h-1.5 flex-1 rounded-full transition-all duration-700 ${
          i < current ? "bg-emerald-400" : i === current ? "bg-blue-500" : "bg-slate-200"
        }`} />
      ))}
    </div>
  )
}

/* ─── File preview components ─────────────────────────────────── */
function ImagePreview({ url, label, size }: { url: string; label: string; size: string }) {
  return (
    <div className="relative rounded-2xl overflow-hidden border-2 border-emerald-300 bg-emerald-50 shadow-sm">
      {/* eslint-disable-next-line @next/next/no-img-element */}
      <img src={url} alt={label} className="w-full h-40 object-cover" />
      <div className="absolute bottom-0 inset-x-0 bg-gradient-to-t from-black/60 to-transparent px-3 py-2 flex items-center gap-2">
        <CheckCircle2 className="h-4 w-4 text-emerald-400 flex-shrink-0" />
        <div>
          <p className="text-white text-xs font-semibold truncate">{label}</p>
          <p className="text-white/70 text-[10px]">{size}</p>
        </div>
      </div>
    </div>
  )
}

function PdfPreview({ name, size }: { name: string; size: string }) {
  return (
    <div className="flex items-center gap-3 p-4 rounded-2xl border-2 border-emerald-300 bg-emerald-50">
      <div className="w-12 h-14 bg-red-100 rounded-lg flex flex-col items-center justify-center flex-shrink-0 border border-red-200">
        <FileText className="h-6 w-6 text-red-500" />
        <span className="text-[9px] font-bold text-red-500 mt-0.5">PDF</span>
      </div>
      <div className="flex-1 min-w-0">
        <p className="font-semibold text-slate-800 text-sm truncate">{name}</p>
        <p className="text-slate-500 text-xs mt-0.5">{size}</p>
      </div>
      <CheckCircle2 className="h-5 w-5 text-emerald-500 flex-shrink-0" />
    </div>
  )
}

/* ─── Processing wait card ────────────────────────────────────── */
function WaitingCard({ label }: { label: string }) {
  return (
    <div className="flex items-center gap-3 p-4 rounded-2xl border border-blue-200 bg-blue-50">
      <LoaderCircle className="h-5 w-5 text-blue-500 animate-spin flex-shrink-0" />
      <div>
        <p className="text-sm font-semibold text-blue-800">{label}</p>
        <p className="text-xs text-blue-600 mt-0.5">This may take a few seconds…</p>
      </div>
    </div>
  )
}

/* ─── Utility ─────────────────────────────────────────────────── */
function fmtBytes(b: number) {
  if (b < 1024) return `${b} B`
  if (b < 1048576) return `${(b/1024).toFixed(1)} KB`
  return `${(b/1048576).toFixed(1)} MB`
}
function useObjectUrl(file: File | null) {
  const url = useMemo(() => (file ? URL.createObjectURL(file) : null), [file])
  useEffect(() => {
    return () => {
      if (url) URL.revokeObjectURL(url)
    }
  }, [url])
  return url
}

/* ─── Main Component ──────────────────────────────────────────── */
export function DashboardShell() {
  const router = useRouter()
  const queryClient = useQueryClient()

  /* modal state */
  const [isOpen, setIsOpen] = useState(false)
  const [modalStep, setModalStep] = useState(0)

  /* form state */
  const [docType, setDocType] = useState<"passport"|"driver_license"|"id_card">("id_card")
  const kycJobId = useSyncExternalStore(
    subscribeActiveJobId,
    getActiveJobIdSnapshot,
    getActiveJobIdServerSnapshot
  )
  const [otpEmail, setOtpEmail] = useState<string|null>(null)
  const [otpCode, setOtpCode] = useState("")
  const [documentFile, setDocumentFile] = useState<File|null>(null)
  const [selfieFile, setSelfieFile] = useState<File|null>(null)
  const [statementFile, setStatementFile] = useState<File|null>(null)
  const [feedback, setFeedback] = useState<string|null>(null)
  const [submittedStep, setSubmittedStep] = useState<number|null>(null) // which step is awaiting backend
  const [livenessAttemptKey, setLivenessAttemptKey] = useState(0)
  const [showResetConfirm, setShowResetConfirm] = useState(false)

  /* object URLs for preview */
  const docUrl     = useObjectUrl(documentFile)
  const selfieUrl  = useObjectUrl(selfieFile)

  /* queries */
  const meQuery = useQuery({ queryKey:["me"], queryFn:() => apiGet<UserProfile>("/api/auth/me") })

  const kycJobsQuery = useQuery({
    queryKey: ["kyc-jobs"],
    queryFn: () => apiGet<KycJobSummary[]>("/api/kyc/jobs"),
  })

  const statusQuery = useQuery({
    queryKey: ["kyc-status", kycJobId],
    queryFn: () => apiGet<KycStatus>(`/api/kyc/status/${kycJobId}`),
    enabled: Boolean(kycJobId),
    refetchInterval: ({ state }) =>
      state.data?.status === "completed" || state.data?.status === "failed" ? false : 2000,
  })

  useEffect(() => {
    const message = statusQuery.error instanceof Error ? statusQuery.error.message : ""
    if (!message || !/not found/i.test(message)) return

    // Recover from stale localStorage job IDs that no longer exist in the backend.
    clearStoredActiveJobId()
    setSubmittedStep(null)
    setModalStep(0)
    setFeedback("Previous KYC session was not found. Please start a new verification session.")
  }, [statusQuery.error])

  const effectiveOtpEmail = otpEmail ?? meQuery.data?.email ?? ""

  /* signal helpers */
  const getSig = useCallback((type: string) =>
    statusQuery.data?.signals.find(s => s.signal_type === type), [statusQuery.data?.signals])

  const ocrComplete = getSig("ocr")?.completed ?? false
  const faceComplete = getSig("face_match")?.completed ?? false
  const docComplete = ocrComplete && faceComplete
  const mpesaComplete = getSig("mpesa")?.completed ?? false
  const otpComplete   = getSig("otp")?.completed ?? false
  const devComplete   = getSig("device_fingerprint")?.completed ?? false
  const allComplete   = docComplete && mpesaComplete && otpComplete && devComplete

  const completionPct = useMemo(() => {
    const done  = statusQuery.data?.signals_completed ?? 0
    const total = statusQuery.data?.signals_total ?? 6
    return Math.round((done / total) * 100)
  }, [statusQuery.data])

  /* resume position */
  const resumeStep = useMemo(() => {
    if (!kycJobId) return 0
    if (allComplete) return 6
    if (!docComplete) return 1
    if (!mpesaComplete) return 3
    if (!otpComplete) return 4
    if (!devComplete) return 5
    return 6
  }, [kycJobId, allComplete, docComplete, mpesaComplete, otpComplete, devComplete])

  /* ── Auto-advance when backend confirms signal ── */
  // Step 2 → 3: doc_verification complete (cross-device detection)
  useEffect(() => {
    if (isOpen && modalStep === 2 && docComplete) {
      const t = setTimeout(() => { setFeedback(null); setSubmittedStep(null); setModalStep(3) }, 1400)
      return () => clearTimeout(t)
    }
  }, [isOpen, modalStep, docComplete])

  // Step 3 → 4: mpesa complete
  useEffect(() => {
    if (isOpen && submittedStep === 3 && mpesaComplete) {
      const t = setTimeout(() => { setFeedback(null); setSubmittedStep(null); setModalStep(4) }, 1400)
      return () => clearTimeout(t)
    }
  }, [isOpen, submittedStep, mpesaComplete])

  // Step 4 → 5: otp complete
  useEffect(() => {
    if (isOpen && submittedStep === 4 && otpComplete) {
      const t = setTimeout(() => { setFeedback(null); setSubmittedStep(null); setModalStep(5) }, 1400)
      return () => clearTimeout(t)
    }
  }, [isOpen, submittedStep, otpComplete])

  /* ── Mutations ── */
  const startMutation = useMutation({
    mutationFn: () => apiPost<{ kyc_job_id:string; status:string }>("/api/kyc/start", { doc_type: docType }),
    onSuccess: (p) => {
      setStoredActiveJobId(p.kyc_job_id)
      setFeedback(null)
      setModalStep(1)
      queryClient.invalidateQueries({ queryKey:["kyc-status", p.kyc_job_id] })
    },
    onError: (e: Error) => setFeedback(e.message),
  })

  const documentMutation = useMutation({
    mutationFn: async (variables: { selfie: File }) => {
      if (!kycJobId || !documentFile)
        throw new Error("Document file is required.")
      const fd = new FormData()
      fd.append("kyc_job_id", kycJobId)
      fd.append("document", documentFile)
      fd.append("selfie", variables.selfie)
      return apiPostForm("/api/kyc/submit-document", fd)
    },
    onSuccess: () => {
      setFeedback("✓ Face match submitted — running checks…")
      setSubmittedStep(2)
      queryClient.invalidateQueries({ queryKey:["kyc-status", kycJobId] })
    },
    onError: (e: Error) => {
      setFeedback(e.message)
      setSubmittedStep(null)
      // Force remount to reset liveness "success" screen when submit fails.
      setLivenessAttemptKey((value) => value + 1)
    },
  })

  const mpesaMutation = useMutation({
    mutationFn: async () => {
      if (!kycJobId || !statementFile) throw new Error("Select the M-Pesa PDF first.")
      const fd = new FormData()
      fd.append("kyc_job_id", kycJobId)
      fd.append("statement", statementFile)
      return apiPostForm("/api/kyc/submit-mpesa", fd)
    },
    onSuccess: () => {
      setFeedback("✓ Statement submitted — analysing…")
      setSubmittedStep(3)
      queryClient.invalidateQueries({ queryKey:["kyc-status", kycJobId] })
    },
    onError: (e: Error) => { setFeedback(e.message); setSubmittedStep(null) },
  })

  const sendOtpMutation = useMutation({
    mutationFn: () => {
      if (!kycJobId) throw new Error("No active session.")
      return apiPost<{ message:string }>("/api/kyc/send-otp", {
        kyc_job_id: kycJobId, email: effectiveOtpEmail,
      })
    },
    onSuccess: (p) => {
      setFeedback("✓ " + p.message)
      queryClient.invalidateQueries({ queryKey:["kyc-status", kycJobId] })
    },
    onError: (e: Error) => setFeedback(e.message),
  })

  const verifyOtpMutation = useMutation({
    mutationFn: () => {
      if (!kycJobId) throw new Error("No active session.")
      return apiPost<{ verified:boolean; message:string }>("/api/kyc/verify-otp", {
        kyc_job_id: kycJobId, email: effectiveOtpEmail, otp: otpCode,
      })
    },
    onSuccess: (p) => {
      setFeedback("✓ " + p.message)
      setSubmittedStep(4)
      queryClient.invalidateQueries({ queryKey:["kyc-status", kycJobId] })
    },
    onError: (e: Error) => { setFeedback(e.message); setSubmittedStep(null) },
  })

  const deviceMutation = useMutation({
    mutationFn: async () => {
      if (!kycJobId) throw new Error("No active session.")
      const signals = await collectDeviceSignals()
      return apiPost("/api/kyc/submit-device", { kyc_job_id: kycJobId, signals })
    },
    onSuccess: () => {
      setFeedback("✓ Device check done.")
      queryClient.invalidateQueries({ queryKey:["kyc-status", kycJobId] })
    },
    onError: (e: Error) => setFeedback(e.message),
  })

  const finaliseMutation = useMutation({
    mutationFn: () => {
      if (!kycJobId) throw new Error("No active session.")
      return apiPost<{ message:string }>("/api/kyc/finalise", { kyc_job_id: kycJobId })
    },
    onSuccess: (p) => {
      setFeedback("✓ " + p.message)
      queryClient.invalidateQueries({ queryKey:["kyc-status", kycJobId] })
      setTimeout(() => { setFeedback(null); setModalStep(6) }, 1200)
    },
    onError: (e: Error) => setFeedback(e.message),
  })

  const logoutMutation = useMutation({
    mutationFn: () => apiPost("/api/auth/logout", {}),
    onSuccess: () => {
      clearStoredActiveJobId()
      router.push("/"); router.refresh()
    },
  })

  const resetMutation = useMutation({
    mutationFn: () => apiPost<{ message: string; jobs_deleted: number }>("/api/kyc/reset", {}),
    onSuccess: () => {
      // Clear all local state so the user lands on a clean step-0
      clearStoredActiveJobId()
      setModalStep(0)
      setDocType("id_card")
      setDocumentFile(null)
      setSelfieFile(null)
      setStatementFile(null)
      setOtpCode("")
      setOtpEmail(null)
      setFeedback(null)
      setSubmittedStep(null)
      setLivenessAttemptKey(k => k + 1)
      setShowResetConfirm(false)
      queryClient.invalidateQueries({ queryKey: ["kyc-status"] })
      queryClient.invalidateQueries({ queryKey: ["kyc-jobs"] })
    },
    onError: (e: Error) => setFeedback(e.message),
  })

  /* helpers */
  function openModal() {
    setFeedback(null)
    setSubmittedStep(null)
    setModalStep(resumeStep)
    setIsOpen(true)
  }

  function illState(done: boolean, pending: boolean): IllState {
    return done ? "done" : pending ? "processing" : "idle"
  }

  /* ─────────────────────────────────────── */
  return (
    <div className="relative min-h-screen bg-slate-950 text-slate-900 font-sans overflow-hidden">
      {/* Background Image */}
      <div className="fixed inset-0 z-0">
        <Image 
          src="https://images.unsplash.com/photo-1550751827-4bd374c3f58b?q=80&w=2500&auto=format&fit=crop"
          alt="Secure Verification Background"
          fill
          className="object-cover opacity-40 mix-blend-overlay"
          priority
        />
        <div className="absolute inset-0 bg-gradient-to-br from-slate-950/95 via-slate-900/80 to-blue-950/90"></div>
        {/* Glow effect */}
        <div className="absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 w-[600px] h-[600px] bg-blue-600/10 rounded-full blur-[100px] pointer-events-none"></div>
      </div>

      <div className="relative z-10 mx-auto flex max-w-7xl flex-col gap-8 px-4 py-8 sm:px-6 lg:px-8">

        {/* Header */}
        <header className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
          <div>
            <Badge className="bg-blue-500/20 text-blue-300 border border-blue-500/30 backdrop-blur-sm">🛡️ KYC Dashboard</Badge>
            <h1 className="text-4xl font-bold text-white mt-2 drop-shadow-md">Secure Verification</h1>
            <p className="text-slate-300 mt-1">Welcome, <span className="font-semibold text-white">{meQuery.data?.full_name || "user"}</span></p>
          </div>
          <Button variant="ghost" size="sm" className="text-slate-400 hover:text-slate-800 self-start sm:self-auto"
            onClick={() => logoutMutation.mutate()} disabled={logoutMutation.isPending}>
            <LogOut className="mr-2 h-4 w-4" /> Sign Out
          </Button>
        </header>

        {/* Stats */}
        <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
          {[
            { label:"KYC Status",  value: statusQuery.data?.status || "idle",               icon:"📋" },
            { label:"Score",       value: statusQuery.data?.score_band || "Pending",         icon:"⭐" },
            { label:"Progress",    value: `${completionPct}%`,                               icon:"✅" },
            { label:"Session",     value: kycJobId ? kycJobId.slice(0,8)+"…" : "—",          icon:"🔑" },
          ].map((s,i) => (
            <Card key={i} className="!p-5 bg-white border-slate-200 shadow-sm">
              <p className="text-xs font-semibold text-slate-400 uppercase tracking-wider">{s.label}</p>
              <p className="text-xl font-bold text-slate-900 mt-1 capitalize">{s.value}</p>
            </Card>
          ))}
        </div>

        {/* Content */}
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-8">

          {/* CTA */}
          <div className="lg:col-span-2">
            <Card className="bg-white border-slate-200 shadow-xl shadow-blue-900/5 h-full flex flex-col justify-center py-16">
              <div className="text-center px-8 space-y-6 max-w-md mx-auto">
                <div className="w-20 h-20 mx-auto rounded-full bg-blue-50 flex items-center justify-center">
                  <ShieldCheck className="w-10 h-10 text-blue-600" />
                </div>
                <div>
                  <h2 className="text-3xl font-bold text-slate-900 mb-2">
                    {allComplete ? "Verification Complete" : resumeStep === 0 ? "Begin Verification" : "Resume Verification"}
                  </h2>
                  <p className="text-slate-500 text-lg leading-relaxed">
                    {allComplete
                      ? "All signals verified. Your identity is fully secured."
                      : resumeStep === 0
                      ? "Start your secure identity journey. Each step is quick and guided."
                      : `You are on step ${resumeStep} of 5. Continue where you left off.`}
                  </p>
                </div>
                {allComplete ? (
                  <div className="w-full space-y-3">
                    <Button size="lg"
                      variant="ghost"
                      className="w-full border-2 border-blue-600 text-blue-700 hover:bg-blue-50 shadow-lg shadow-blue-500/20 py-6 text-lg rounded-xl font-semibold"
                      onClick={() => window.open(`/api/kyc/report/${kycJobId}`, "_blank")}>
                      <FileText className="mr-2 h-5 w-5" />
                      Download PDF Report
                    </Button>
                    {/* ── Reset / Redo button ── */}
                    {!showResetConfirm ? (
                      <button
                        id="redo-kyc-btn"
                        className="w-full flex items-center justify-center gap-2 py-3 text-sm font-semibold text-slate-500 hover:text-rose-600 border border-slate-200 hover:border-rose-300 rounded-xl transition-all duration-200 hover:bg-rose-50"
                        onClick={() => setShowResetConfirm(true)}>
                        <RotateCcw className="h-4 w-4" />
                        Start a New KYC Workflow
                      </button>
                    ) : (
                      <div className="p-4 rounded-xl border border-rose-200 bg-rose-50 space-y-3">
                        <p className="text-sm font-semibold text-rose-800 text-center">
                          ⚠️ This will erase your current KYC session and all signals. Are you sure?
                        </p>
                        <div className="flex gap-2">
                          <Button
                            id="confirm-reset-btn"
                            className="flex-1 bg-rose-600 hover:bg-rose-700 text-white rounded-lg py-2"
                            onClick={() => resetMutation.mutate()}
                            disabled={resetMutation.isPending}>
                            {resetMutation.isPending
                              ? <><LoaderCircle className="mr-1 h-4 w-4 animate-spin" /> Resetting…</>
                              : "Yes, Reset Everything"}
                          </Button>
                          <Button
                            variant="secondary"
                            className="flex-1 rounded-lg py-2"
                            onClick={() => setShowResetConfirm(false)}
                            disabled={resetMutation.isPending}>
                            Cancel
                          </Button>
                        </div>
                      </div>
                    )}
                  </div>
                ) : (
                  <Button size="lg"
                    className="w-full bg-blue-600 hover:bg-blue-700 text-white shadow-lg shadow-blue-500/20 py-6 text-lg rounded-xl"
                    onClick={openModal}>
                    <Sparkles className="mr-2 h-5 w-5" />
                    {resumeStep === 0 ? "Start KYC Session" : "Continue Verification"}
                  </Button>
                )}
                {/* Reset button when in-progress (not yet complete) */}
                {kycJobId && !allComplete && (
                  <div className="pt-1">
                    {!showResetConfirm ? (
                      <button
                        id="reset-inprogress-btn"
                        className="w-full text-sm text-slate-400 hover:text-rose-500 transition-colors flex items-center justify-center gap-1 py-1"
                        onClick={() => setShowResetConfirm(true)}>
                        <RotateCcw className="h-3 w-3" /> Reset and start fresh
                      </button>
                    ) : (
                      <div className="p-4 rounded-xl border border-rose-200 bg-rose-50 space-y-3 text-left">
                        <p className="text-sm font-semibold text-rose-800">
                          ⚠️ This will erase your current session. Are you sure?
                        </p>
                        <div className="flex gap-2">
                          <Button
                            className="flex-1 bg-rose-600 hover:bg-rose-700 text-white rounded-lg py-2 text-sm"
                            onClick={() => resetMutation.mutate()}
                            disabled={resetMutation.isPending}>
                            {resetMutation.isPending
                              ? <><LoaderCircle className="mr-1 h-3 w-3 animate-spin" /> Resetting…</>
                              : "Yes, Reset"}
                          </Button>
                          <Button variant="secondary" className="flex-1 rounded-lg py-2 text-sm"
                            onClick={() => setShowResetConfirm(false)}
                            disabled={resetMutation.isPending}>
                            Cancel
                          </Button>
                        </div>
                      </div>
                    )}
                  </div>
                )}
              </div>
            </Card>
          </div>

          {/* Signals sidebar */}
          <div className="space-y-6">
            <Card className="bg-white border-slate-200 shadow-sm">
              <CardTitle className="text-slate-800 mb-4">Verification Steps</CardTitle>
              {/* progress bar */}
              <div className="flex justify-between text-sm mb-1">
                <span className="text-slate-500 font-medium">Overall</span>
                <span className="font-bold text-blue-600">{completionPct}%</span>
              </div>
              <div className="w-full bg-slate-100 rounded-full h-3 mb-5">
                <div className="bg-blue-600 h-3 rounded-full transition-all duration-700" style={{ width:`${completionPct}%` }} />
              </div>
              <div className="space-y-2">
                {[
                  { key:"ocr",                   label:"Document OCR" },
                  { key:"face_match",            label:"Face + Liveness" },
                  { key:"mpesa",                 label:"M-Pesa Statement" },
                  { key:"otp",                   label:"OTP Verification" },
                  { key:"device_fingerprint",    label:"Device Trust" },
                ].map(({ key, label }) => {
                  const s = getSig(key)
                  return (
                    <div key={key} className="flex items-center justify-between p-3 rounded-xl bg-slate-50 border border-slate-100">
                      <div className="flex items-center gap-2">
                        {s?.completed
                          ? <CheckCircle2 className="h-4 w-4 text-emerald-500" />
                          : <Clock className="h-4 w-4 text-amber-400" />}
                        <span className="text-sm font-medium text-slate-700">{label}</span>
                      </div>
                      {s && <span className="text-xs font-bold bg-blue-100 text-blue-700 px-2 py-0.5 rounded-full">{s.score_awarded} pts</span>}
                    </div>
                  )
                })}
              </div>
              {/* signal details if any */}
              {statusQuery.data?.signals && statusQuery.data.signals.length > 0 && (
                <div className="mt-4 space-y-2">
                  {statusQuery.data.signals.map(s => s.details && (
                    <div key={s.signal_type} className="p-2 rounded-lg bg-blue-50 border border-blue-100">
                      <p className="text-xs font-bold text-blue-700 uppercase">{s.signal_type.replace(/_/g," ")}</p>
                      <p className="text-xs text-slate-600 mt-0.5">{s.details}</p>
                    </div>
                  ))}
                </div>
              )}
            </Card>

            {/* ── KYC History Card ── */}
            {kycJobsQuery.data && kycJobsQuery.data.length > 0 && (
              <Card className="bg-white border-slate-200 shadow-sm">
                <CardTitle className="text-slate-800 mb-4 flex items-center gap-2">
                  <History className="h-4 w-4 text-blue-500" /> KYC History
                </CardTitle>
                <div className="space-y-2">
                  {kycJobsQuery.data.map((job, i) => (
                    <div key={job.kyc_job_id}
                      className={`p-3 rounded-xl border text-xs ${
                        i === 0 ? "border-blue-200 bg-blue-50" : "border-slate-100 bg-slate-50"
                      }`}>
                      <div className="flex items-center justify-between mb-1">
                        <span className="font-mono text-slate-500">{job.kyc_job_id.slice(0,8)}…</span>
                        <span className={`font-bold uppercase px-2 py-0.5 rounded-full ${
                          job.status === "completed" ? "bg-emerald-100 text-emerald-700" :
                          job.status === "failed"    ? "bg-rose-100 text-rose-700" :
                          job.status === "processing" ? "bg-blue-100 text-blue-700" :
                                                        "bg-amber-100 text-amber-700"
                        }`}>{job.status}</span>
                      </div>
                      <div className="flex items-center justify-between text-slate-500">
                        <span>{job.signals_completed}/{job.signals_total} signals</span>
                        {job.score_band && <span className="font-semibold capitalize">{job.score_band}</span>}
                      </div>
                      <p className="text-slate-400 mt-1">
                        {new Date(job.created_at).toLocaleDateString("en-GB", { day:"2-digit", month:"short", year:"numeric" })}
                      </p>
                    </div>
                  ))}
                </div>
              </Card>
            )}
          </div>
        </div>
      </div>

      {/* ─── KYC Modal ─────────────────────────────────────────── */}
      {isOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/40 backdrop-blur-sm p-4"
          onClick={e => { if (e.target === e.currentTarget) setIsOpen(false) }}>
          <div className="bg-white w-full max-w-lg rounded-3xl shadow-2xl flex flex-col max-h-[92vh] overflow-hidden">

            {/* Header */}
            <div className="px-6 pt-5 pb-4 border-b border-slate-100 flex-shrink-0">
              <div className="flex justify-between items-start">
                <div>
                  <p className="text-xs font-bold uppercase tracking-widest text-blue-500">
                    {modalStep >= 1 && modalStep <= 5 ? `Step ${modalStep} of 5` : modalStep === 6 ? "Complete" : "Start"}
                  </p>
                  <h3 className="text-xl font-bold text-slate-900 mt-0.5">{STEP_META[modalStep]?.label}</h3>
                  <p className="text-sm text-slate-500">{STEP_META[modalStep]?.subtitle}</p>
                </div>
                <button onClick={() => setIsOpen(false)}
                  className="text-slate-400 hover:text-slate-800 bg-slate-100 hover:bg-slate-200 p-2 rounded-full transition-colors mt-1">
                  <X className="w-4 h-4" />
                </button>
              </div>
              {modalStep > 0 && modalStep < 6 && <StepStrip current={modalStep - 1} />}
            </div>

            {/* Body */}
            <div className="p-7 overflow-y-auto flex-grow">

              {/* ── Step 0: Select doc type ── */}
              {modalStep === 0 && (
                <div className="space-y-6">
                  <IdCardIllustration state="idle" />
                  <p className="text-center text-slate-500 text-sm">
                    Choose the government-issued document you&apos;ll scan for verification.
                  </p>
                  <select value={docType} onChange={e => setDocType(e.target.value as typeof docType)}
                    className="w-full rounded-xl border border-slate-200 bg-slate-50 px-4 py-4 text-slate-900 font-medium outline-none focus:border-blue-500 focus:ring-4 focus:ring-blue-500/20">
                    <option value="id_card">🪪 National ID Card</option>
                    <option value="passport">📘 Passport</option>
                    <option value="driver_license">🚗 Driver&apos;s License</option>
                  </select>
                  <Button className="w-full bg-blue-600 hover:bg-blue-700 text-white py-5 rounded-xl text-base"
                    onClick={() => startMutation.mutate()} disabled={startMutation.isPending}>
                    {startMutation.isPending
                      ? <><LoaderCircle className="mr-2 h-4 w-4 animate-spin" /> Starting…</>
                      : <>Start Session <ChevronRight className="ml-1 h-4 w-4" /></>}
                  </Button>
                </div>
              )}

              {/* ── Step 1: Document upload (OCR) ── */}
              {modalStep === 1 && (
                <div className="space-y-5">
                  {documentFile && docUrl
                    ? <ImagePreview url={docUrl} label={documentFile.name} size={fmtBytes(documentFile.size)} />
                    : <IdCardIllustration state="idle" />}
                  <div className="space-y-2">
                    <label className="text-sm font-semibold text-slate-700 block">
                      Upload your {docType === "passport" ? "Passport" : docType === "driver_license" ? "Driver's License" : "National ID"}
                    </label>
                    <p className="text-xs text-slate-500">
                      Clear, flat image. Both sides readable. No glare or shadows.
                    </p>
                    <Input type="file" accept="image/*,.pdf"
                      className="bg-slate-50 border-slate-200 file:bg-blue-50 file:text-blue-700 file:border-0 file:rounded-md file:px-3 file:py-1 cursor-pointer py-2 pl-2"
                      onChange={e => setDocumentFile(e.target.files?.[0] ?? null)} />
                  </div>
                  {documentFile && (
                    <Button className="w-full bg-blue-600 hover:bg-blue-700 text-white py-5 rounded-xl"
                      onClick={() => { setFeedback(null); setModalStep(2) }}>
                      Document ready — Continue to Face Match <ChevronRight className="ml-1 h-4 w-4" />
                    </Button>
                  )}
                </div>
              )}

              {/* ── Step 2: Selfie (Face match) ── */}
              {modalStep === 2 && (
                <div className="space-y-5">
                  {submittedStep === 2 && !docComplete ? (
                    <>
                      <FaceIllustration state="processing" />
                      <WaitingCard label="Running OCR, face matching, and liveness checks…" />
                    </>
                  ) : docComplete ? (
                    <>
                      <FaceIllustration state="done" />
                      <div className="flex items-center gap-2 justify-center text-emerald-600 font-semibold py-2">
                        <CheckCircle2 className="h-5 w-5" /> Face match confirmed! Advancing…
                      </div>
                    </>
                  ) : (
                    <>
                      {/* show doc thumbnail as reference */}
                      {documentFile && docUrl && (
                        <div className="flex items-center gap-3 p-3 rounded-xl bg-slate-50 border border-slate-200">
                          {/* eslint-disable-next-line @next/next/no-img-element */}
                          <img src={docUrl} alt="Document" className="w-14 h-10 object-cover rounded-lg border" />
                          <div>
                            <p className="text-xs font-semibold text-slate-700">Using this document for comparison</p>
                            <p className="text-[11px] text-slate-500 truncate max-w-[200px]">{documentFile.name}</p>
                          </div>
                          <CheckCircle2 className="h-4 w-4 text-emerald-500 ml-auto flex-shrink-0" />
                        </div>
                      )}
                      
                      <div className="mt-4">
                        <LivenessStreamer
                           key={livenessAttemptKey}
                           isSubmitting={documentMutation.isPending}
                           onCaptureComplete={(selfie) => {
                             setFeedback(null)
                             documentMutation.mutate({ selfie })
                           }}
                        />
                      </div>
                    </>
                  )}
                </div>
              )}

              {/* ── Step 3: M-Pesa statement ── */}
              {modalStep === 3 && (
                <div className="space-y-5">
                  {submittedStep === 3 && !mpesaComplete ? (
                    <>
                      <MPesaIllustration state="processing" />
                      <WaitingCard label="Analysing your M-Pesa statement…" />
                    </>
                  ) : mpesaComplete ? (
                    <>
                      <MPesaIllustration state="done" />
                      <div className="flex items-center gap-2 justify-center text-emerald-600 font-semibold py-2">
                        <CheckCircle2 className="h-5 w-5" /> Statement verified! Advancing…
                      </div>
                    </>
                  ) : (
                    <>
                      {statementFile
                        ? <><MPesaIllustration state="idle" /><PdfPreview name={statementFile.name} size={fmtBytes(statementFile.size)} /></>
                        : <MPesaIllustration state="idle" />}
                      <div className="space-y-2">
                        <label className="text-sm font-semibold text-slate-700">M-Pesa Statement PDF</label>
                        <p className="text-xs text-slate-500">
                          Download from MySafaricom app or by SMS request. The document must be readable.
                        </p>
                        <Input type="file" accept="application/pdf,.pdf"
                          className="bg-slate-50 border-slate-200 file:bg-blue-50 file:text-blue-700 file:border-0 file:rounded-md file:px-3 file:py-1 cursor-pointer py-2 pl-2"
                          onChange={e => setStatementFile(e.target.files?.[0] ?? null)} />
                      </div>
                      <Button className="w-full bg-blue-600 hover:bg-blue-700 text-white py-5 rounded-xl"
                        disabled={!statementFile || mpesaMutation.isPending}
                        onClick={() => { setFeedback(null); mpesaMutation.mutate() }}>
                        {mpesaMutation.isPending
                          ? <><LoaderCircle className="mr-2 h-4 w-4 animate-spin" /> Uploading…</>
                          : "Submit Statement"}
                      </Button>
                    </>
                  )}
                </div>
              )}

              {/* ── Step 4: OTP ── */}
              {modalStep === 4 && (
                <div className="space-y-5">
                  {submittedStep === 4 && !otpComplete ? (
                    <>
                      <OTPIllustration state="processing" />
                      <WaitingCard label="Verifying your OTP code…" />
                    </>
                  ) : otpComplete ? (
                    <>
                      <OTPIllustration state="done" />
                      <div className="flex items-center gap-2 justify-center text-emerald-600 font-semibold py-2">
                        <CheckCircle2 className="h-5 w-5" /> Email verified! Advancing…
                      </div>
                    </>
                  ) : (
                    <>
                      <OTPIllustration state={sendOtpMutation.isPending ? "processing" : "idle"} />
                      <div className="space-y-4">
                        <div className="space-y-2">
                          <label className="text-sm font-semibold text-slate-700">Your email address</label>
                          <div className="flex gap-2">
                            <Input value={effectiveOtpEmail} onChange={e => setOtpEmail(e.target.value)}
                              placeholder="user@example.com"
                              className="bg-slate-50 border-slate-200 flex-1" />
                            <Button variant="secondary" className="whitespace-nowrap shrink-0"
                              onClick={() => { setFeedback(null); sendOtpMutation.mutate() }}
                              disabled={sendOtpMutation.isPending}>
                              {sendOtpMutation.isPending
                                ? <LoaderCircle className="h-4 w-4 animate-spin" />
                                : "Send Code"}
                            </Button>
                          </div>
                        </div>
                        {sendOtpMutation.isSuccess && (
                          <div className="space-y-2">
                            <label className="text-sm font-semibold text-slate-700">Enter the code sent to your email</label>
                            <Input value={otpCode} onChange={e => setOtpCode(e.target.value)}
                              placeholder="• • • • • •" maxLength={6}
                              className="bg-slate-50 border-slate-200 text-center text-2xl tracking-[0.6em] font-mono py-4" />
                            <Button className="w-full bg-blue-600 hover:bg-blue-700 text-white py-5 rounded-xl"
                              disabled={otpCode.length < 4 || verifyOtpMutation.isPending}
                              onClick={() => { setFeedback(null); verifyOtpMutation.mutate() }}>
                              {verifyOtpMutation.isPending
                                ? <><LoaderCircle className="mr-2 h-4 w-4 animate-spin" /> Verifying…</>
                                : "Confirm Code"}
                            </Button>
                          </div>
                        )}
                      </div>
                    </>
                  )}
                </div>
              )}

              {/* ── Step 5: Device + Finalise ── */}
              {modalStep === 5 && (
                <div className="space-y-5">
                  <DeviceIllustration state={illState(devComplete, deviceMutation.isPending)} />
                  <p className="text-sm text-slate-500 text-center">
                    A quick device trust check confirms your session is genuine. Then we finalise your KYC report.
                  </p>
                  <div className="space-y-3">
                    <Button className={`w-full py-5 rounded-xl transition-all ${devComplete ? "bg-emerald-50 text-emerald-700 border border-emerald-200" : "bg-slate-100 hover:bg-slate-200 text-slate-800"}`}
                      disabled={deviceMutation.isPending || devComplete}
                      onClick={() => { setFeedback(null); deviceMutation.mutate() }}>
                      {deviceMutation.isPending
                        ? <><LoaderCircle className="mr-2 h-4 w-4 animate-spin" /> Scanning…</>
                        : devComplete
                        ? <><CheckCircle2 className="mr-2 h-4 w-4 text-emerald-500" /> Device Trust Confirmed</>
                        : "Run Device Trust Check"}
                    </Button>
                    <Button className="w-full bg-blue-600 hover:bg-blue-700 disabled:opacity-40 text-white py-5 rounded-xl shadow-lg shadow-blue-500/20"
                      disabled={finaliseMutation.isPending || !statusQuery.data?.ready_for_finalise}
                      onClick={() => { setFeedback(null); finaliseMutation.mutate() }}>
                      {finaliseMutation.isPending
                        ? <><LoaderCircle className="mr-2 h-4 w-4 animate-spin" /> Generating report…</>
                        : "Finalise & Generate Report"}
                    </Button>
                    {!statusQuery.data?.ready_for_finalise && devComplete && (
                      <p className="text-xs text-slate-500 text-center">Waiting for all signals before finalising…</p>
                    )}
                  </div>
                </div>
              )}

              {/* ── Step 6: Done ── */}
              {modalStep === 6 && (
                <div className="flex flex-col items-center gap-6 py-4 text-center">
                  <div className="w-28 h-28 rounded-full bg-emerald-50 flex items-center justify-center kyc-bounce-in">
                    <CheckCircle2 className="w-14 h-14 text-emerald-500" />
                  </div>
                  <div>
                    <h2 className="text-2xl font-bold text-slate-900">Verification Complete!</h2>
                    <p className="text-slate-500 mt-2 text-base leading-relaxed">
                      All verification signals have been processed and locked.
                    </p>
                    {statusQuery.data?.score !== null && (
                      <div className="mt-4 inline-flex items-center gap-2 bg-blue-50 border border-blue-100 rounded-full px-5 py-2">
                        <span className="text-blue-700 font-bold text-xl">{statusQuery.data?.score}</span>
                        <span className="text-blue-500 text-sm font-medium">/ 100 — {statusQuery.data?.score_band}</span>
                      </div>
                    )}
                  </div>
                  
                  {statusQuery.data?.signals && (
                    <div className="w-full text-left bg-slate-50 border border-slate-200 p-4 rounded-xl space-y-3">
                      <h3 className="text-sm font-semibold text-slate-700 border-b border-slate-200 pb-2">Signals Breakdown</h3>
                      <div className="space-y-2">
                        {statusQuery.data.signals.map((s, i) => (
                          <div key={i} className="flex flex-col border-b border-slate-100 pb-2 last:border-0 last:pb-0">
                            <div className="flex items-center justify-between text-sm">
                              <span className="font-semibold text-slate-700 capitalize">{s.signal_type.replace(/_/g, " ")}</span>
                              <span className={`text-[11px] uppercase tracking-wider font-bold px-2 py-0.5 rounded-full ${
                                s.status === "passed" ? "bg-emerald-100 text-emerald-700" :
                                s.status === "failed" ? "bg-rose-100 text-rose-700" : "bg-amber-100 text-amber-700"
                              }`}>
                                {s.status}
                              </span>
                            </div>
                            <span className="text-[11px] text-slate-500 mt-0.5 line-clamp-1">{s.details}</span>
                          </div>
                        ))}
                      </div>
                    </div>
                  )}

                  <div className="w-full space-y-3 mt-2">
                    <Button
                      variant="ghost"
                      className="w-full py-5 rounded-xl border-2 border-blue-600 text-blue-700 hover:bg-blue-50 font-semibold"
                      onClick={() => window.open(`/api/kyc/report/${kycJobId}`, "_blank")}
                    >
                      <FileText className="w-4 h-4 mr-2" />
                      Download PDF Report
                    </Button>
                    <Button className="w-full bg-slate-900 hover:bg-slate-800 text-white py-5 rounded-xl text-base"
                      onClick={() => setIsOpen(false)}>
                      Close Dashboard
                    </Button>

                    {/* ── Redo from within the completion modal ── */}
                    <div className="pt-1 border-t border-slate-100">
                      {!showResetConfirm ? (
                        <button
                          id="redo-kyc-modal-btn"
                          className="w-full flex items-center justify-center gap-2 py-3 text-sm font-semibold text-slate-400 hover:text-rose-600 rounded-xl transition-all duration-200 hover:bg-rose-50"
                          onClick={() => setShowResetConfirm(true)}>
                          <RotateCcw className="h-4 w-4" />
                          Start a New KYC Workflow
                        </button>
                      ) : (
                        <div className="p-4 rounded-xl border border-rose-200 bg-rose-50 space-y-3 text-left">
                          <p className="text-sm font-semibold text-rose-800 text-center">
                            ⚠️ This will delete this completed session. Your PDF report will remain on disk. Continue?
                          </p>
                          <div className="flex gap-2">
                            <Button
                              id="confirm-reset-modal-btn"
                              className="flex-1 bg-rose-600 hover:bg-rose-700 text-white rounded-lg py-2 text-sm"
                              onClick={() => { resetMutation.mutate(); setIsOpen(false) }}
                              disabled={resetMutation.isPending}>
                              {resetMutation.isPending
                                ? <><LoaderCircle className="mr-1 h-3 w-3 animate-spin" /> Resetting…</>
                                : "Yes, Start Fresh"}
                            </Button>
                            <Button variant="secondary" className="flex-1 rounded-lg py-2 text-sm"
                              onClick={() => setShowResetConfirm(false)}
                              disabled={resetMutation.isPending}>
                              Cancel
                            </Button>
                          </div>
                        </div>
                      )}
                    </div>
                  </div>
                </div>
              )}

              {/* Feedback */}
              {feedback && modalStep !== 6 && (
                <div className={`mt-5 p-4 rounded-xl border text-sm font-medium flex items-start gap-2 ${
                  feedback.startsWith("✓")
                    ? "bg-emerald-50 border-emerald-200 text-emerald-700"
                    : "bg-rose-50 border-rose-200 text-rose-700"
                }`}>
                  {feedback.startsWith("✓")
                    ? <CheckCircle2 className="h-4 w-4 mt-0.5 flex-shrink-0" />
                    : <AlertCircle className="h-4 w-4 mt-0.5 flex-shrink-0" />}
                  {feedback}
                </div>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
