"use client"

import { useEffect, useState } from "react"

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

const STEPS = [
  { id: 'doc', title: 'Document Scan', Comp: IdCardIllustration, desc: 'Verifying government-issued ID' },
  { id: 'face', title: 'Face Match', Comp: FaceIllustration, desc: 'Matching selfie to document' },
  { id: 'mpesa', title: 'Financial Check', Comp: MPesaIllustration, desc: 'Analyzing M-Pesa statement' },
  { id: 'otp', title: 'OTP Verify', Comp: OTPIllustration, desc: 'Confirming contact details' },
  { id: 'device', title: 'Device Trust', Comp: DeviceIllustration, desc: 'Validating session security' },
]

export function CinematicWorkflow() {
  const [stepIndex, setStepIndex] = useState(0)
  const [phase, setPhase] = useState<IllState>('idle')

  useEffect(() => {
    let mounted = true
    
    const runCycle = async () => {
      // initial wait
      await new Promise(r => setTimeout(r, 1000))
      
      while (mounted) {
        for (let i = 0; i < STEPS.length; i++) {
          if (!mounted) return
          setStepIndex(i)
          setPhase('idle')
          await new Promise(r => setTimeout(r, 600))
          
          if (!mounted) return
          setPhase('processing')
          await new Promise(r => setTimeout(r, 1800))
          
          if (!mounted) return
          setPhase('done')
          await new Promise(r => setTimeout(r, 1200))
        }
        
        if (!mounted) return
        setStepIndex(STEPS.length) // All Done
        await new Promise(r => setTimeout(r, 3500))
        
        // Reset to beginning smoothly
        setStepIndex(0)
        setPhase('idle')
      }
    }
    
    runCycle()
    
    return () => { mounted = false }
  }, [])

  const CurrentComp = stepIndex < STEPS.length ? STEPS[stepIndex].Comp : null

  return (
    <div className="relative w-full aspect-square md:aspect-[4/3] flex flex-col items-center justify-center bg-white rounded-3xl border border-slate-100 shadow-2xl overflow-hidden p-6 group">
      {/* Decorative background grid/gradients */}
      <div className="absolute inset-0 bg-[linear-gradient(to_right,#f8fafc_1px,transparent_1px),linear-gradient(to_bottom,#f8fafc_1px,transparent_1px)] bg-[size:24px_24px] [mask-image:radial-gradient(ellipse_60%_50%_at_50%_0%,#000_70%,transparent_100%)] opacity-70 pointer-events-none transition-opacity duration-1000 group-hover:opacity-100" />
      <div className="absolute inset-0 bg-gradient-to-t from-white via-white/80 to-transparent pointer-events-none" />
      
      <div className="relative z-10 w-full max-w-sm flex flex-col items-center">
        <div className="h-56 flex items-center justify-center mb-6 transform transition-all duration-700 hover:scale-105">
          {CurrentComp ? (
            <CurrentComp state={phase} />
          ) : (
            <div className="flex flex-col items-center justify-center text-emerald-500 kyc-bounce-in">
              <svg className="w-24 h-24 mb-4" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z" />
              </svg>
              <h3 className="text-2xl font-bold text-slate-900 tracking-tight">Verification Complete</h3>
              <p className="text-slate-500 mt-2 text-sm text-center">Identity secured with bank-grade encryption</p>
            </div>
          )}
        </div>
        
        <div className={`w-full space-y-4 px-4 text-center transition-opacity duration-500 ${stepIndex < STEPS.length ? 'opacity-100' : 'opacity-0'}`}>
          {stepIndex < STEPS.length && (
            <>
              <div>
                <p className="text-xs font-bold tracking-widest text-blue-500 uppercase mb-2 drop-shadow-sm">
                  Step {stepIndex + 1} of {STEPS.length}
                </p>
                <h3 className="text-3xl font-extrabold text-slate-900 tracking-tight">{STEPS[stepIndex].title}</h3>
                <p className="text-slate-500 mt-3 text-sm font-medium h-5">{STEPS[stepIndex].desc}</p>
              </div>
              
              <div className="flex justify-center items-center gap-2.5 mt-8">
                {STEPS.map((_, i) => (
                  <div 
                    key={i} 
                    className={`h-2 rounded-full transition-all duration-500 shadow-sm ${
                      i < stepIndex ? "bg-emerald-400 w-10 shadow-emerald-400/20" : 
                      i === stepIndex ? "bg-blue-500 w-10 shadow-blue-500/20" : "bg-slate-100 border border-slate-200 w-3"
                    }`} 
                  />
                ))}
              </div>
            </>
          )}
        </div>
      </div>
      
      {/* Floating badges */}
      <div className="absolute top-4 left-4 bg-white/80 backdrop-blur border border-slate-200 rounded-full px-3 py-1.5 flex items-center gap-2 shadow-sm animate-fade-in-up" style={{ animationDelay: '0.2s' }}>
        <span className="relative flex h-2 w-2">
          <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-emerald-400 opacity-75"></span>
          <span className="relative inline-flex rounded-full h-2 w-2 bg-emerald-500"></span>
        </span>
        <span className="text-[10px] font-bold text-slate-600 uppercase tracking-wider">Live System</span>
      </div>
    </div>
  )
}
