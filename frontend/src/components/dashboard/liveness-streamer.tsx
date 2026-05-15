"use client"

import { useState, useEffect, useRef } from "react"
import { Camera, ShieldCheck, CheckCircle2, ScanFace, Activity } from "lucide-react"
import { Button } from "@/components/ui/button"

type LivenessStep = "intro" | "permission" | "ready" | "blink-check" | "movement-1" | "movement-2" | "success" | "error"
type MovementType = "nod" | "shake"

export function LivenessStreamer({
  onCaptureComplete,
  isSubmitting
}: {
  onCaptureComplete: (selfie: File) => void
  isSubmitting?: boolean
}) {
  const videoRef = useRef<HTMLVideoElement>(null)
  const canvasRef = useRef<HTMLCanvasElement>(null)
  const streamRef = useRef<MediaStream | null>(null)
  const processingRef = useRef(false)

  const [step, setStep] = useState<LivenessStep>("intro")
  const [errorMsg, setErrorMsg] = useState("")
  const [hint, setHint] = useState("")
  
  // Randomize movements on start
  const [movements, setMovements] = useState<MovementType[]>(["nod", "shake"])
  
  // Progress indicators
  const [blinksCount, setBlinksCount] = useState(0)
  const [movementProgress, setMovementProgress] = useState(0)
  
  // Debug stats
  const [debug, setDebug] = useState<{ faceDetected: boolean; pitch: number | null; yaw: number | null; roll: number | null; ear: number | null; error?: string }>({
    faceDetected: false, pitch: null, yaw: null, roll: null, ear: null
  })

  const finalCaptureRef = useRef<Blob | null>(null)

  // Tracking history for analysis
  const historyRef = useRef<{ timestamp: number, ear: number, pitch: number, yaw: number }[]>([])
  const blinkStateRef = useRef<{ inBlink: boolean; count: number; lastBlinkTime: number }>({ inBlink: false, count: 0, lastBlinkTime: 0 })

  const startCamera = async () => {
    setStep("permission")
    try {
      if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
        throw new Error("WebRTC not supported or insecure context.")
      }
      
      const constraints: MediaStreamConstraints = {
        video: { facingMode: "user", width: { ideal: 1280 }, height: { ideal: 720 } },
        audio: false
      }
      
      const stream = await navigator.mediaDevices.getUserMedia(constraints)
      streamRef.current = stream

      if (videoRef.current) {
        videoRef.current.srcObject = stream
        videoRef.current.play()
      }

      // Randomize movements
      setMovements(Math.random() > 0.5 ? ["nod", "shake"] : ["shake", "nod"])
      setStep("ready")
    } catch (err: unknown) {
      console.error(err)
      setErrorMsg("Failed to access camera. Check your browser settings.")
      setStep("error")
    }
  }

  const stopCamera = () => {
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((track) => track.stop())
      streamRef.current = null
    }
  }

  useEffect(() => {
    return () => stopCamera()
  }, [])

  const capturePreviewBlob = async (targetW = 640) => {
    if (!videoRef.current || !canvasRef.current) return null
    const video = videoRef.current
    const canvas = canvasRef.current
    if (!video.videoWidth || !video.videoHeight) return null

    const scale = targetW / video.videoWidth
    const targetH = Math.max(180, Math.round(video.videoHeight * scale))
    canvas.width = targetW
    canvas.height = targetH

    const ctx = canvas.getContext("2d")
    if (!ctx) return null
    ctx.drawImage(video, 0, 0, canvas.width, canvas.height)

    return await new Promise<Blob | null>((resolve) => {
      canvas.toBlob((blob) => resolve(blob), "image/jpeg", 0.85)
    })
  }

  async function finishSequence() {
    let finalBlob = finalCaptureRef.current
    if (!finalBlob) {
      finalBlob = await takeHighResCapture()
      finalCaptureRef.current = finalBlob
    }

    if (!finalBlob) {
      setErrorMsg("Could not capture a final selfie frame. Please retry.")
      setStep("error")
      return
    }

    setStep("success")
    stopCamera()
    const f1 = new File([finalBlob], "selfie.jpg", { type: "image/jpeg" })
    onCaptureComplete(f1)
  }

  // Trigger high-res capture
  const takeHighResCapture = async (): Promise<Blob | null> => {
    if (!videoRef.current || !canvasRef.current) return null
    const video = videoRef.current
    const canvas = canvasRef.current
    if (!video.videoWidth) return null
    canvas.width = video.videoWidth
    canvas.height = video.videoHeight
    const ctx = canvas.getContext("2d")
    if (!ctx) return null
    ctx.drawImage(video, 0, 0, canvas.width, canvas.height)
    
    return await new Promise<Blob | null>((resolve) => {
      canvas.toBlob((blob) => resolve(blob), "image/jpeg", 0.95)
    })
  }

  useEffect(() => {
    const isTrackingStep = step === "blink-check" || step === "movement-1" || step === "movement-2"
    if (!isTrackingStep) return

    // Clear history on step change
    historyRef.current = []
    setMovementProgress(0)

    const timer = setInterval(async () => {
      if (processingRef.current) return
      processingRef.current = true

      const blob = await capturePreviewBlob()
      if (!blob) {
        processingRef.current = false
        return
      }

      const form = new FormData()
      form.append("frame", new File([blob], "frame.jpg", { type: "image/jpeg" }))

      try {
        const res = await fetch("/api/kyc/liveness-frame", { method: "POST", body: form })
        const payload = await res.json().catch(() => ({}))
        
        const faceDetected = Boolean(payload?.face_detected)
        const yaw = typeof payload?.yaw === "number" ? payload.yaw : null
        const pitch = typeof payload?.pitch === "number" ? payload.pitch : null
        const roll = typeof payload?.roll === "number" ? payload.roll : null
        const ear = typeof payload?.ear === "number" ? payload.ear : null

        setDebug({ faceDetected, pitch, yaw, roll, ear, error: payload?.error })

        if (faceDetected && ear !== null && yaw !== null && pitch !== null) {
          const now = Date.now()
          historyRef.current.push({ timestamp: now, ear, pitch, yaw })
          
          // Keep only last 10 seconds of history
          historyRef.current = historyRef.current.filter(h => now - h.timestamp < 10000)

          if (step === "blink-check") {
            const bState = blinkStateRef.current
            // Natural blink logic: EAR drops below threshold (e.g. 0.22) then goes back up
            if (!bState.inBlink && ear < 0.22) {
              bState.inBlink = true
            } else if (bState.inBlink && ear > 0.25) {
              bState.inBlink = false
              // Prevent counting blinks that are too close together (e.g. within 300ms)
              if (now - bState.lastBlinkTime > 300) {
                bState.count += 1
                bState.lastBlinkTime = now
                setBlinksCount(bState.count)
              }
            }

            if (bState.count >= 2) {
               // Capture a nice straight face immediately after passing blink check
               finalCaptureRef.current = await takeHighResCapture()
               setTimeout(() => setStep("movement-1"), 800)
            } else {
               setHint("Look straight and blink naturally 2 times")
            }
          } 
          else if (step === "movement-1" || step === "movement-2") {
            const mType = step === "movement-1" ? movements[0] : movements[1]
            
            // Check recent history (last 3 seconds) for movement variance
            const recent = historyRef.current.filter(h => now - h.timestamp < 3000)
            if (mType === "nod") {
              const pitches = recent.map(h => h.pitch)
              const minP = Math.min(...pitches)
              const maxP = Math.max(...pitches)
              const variance = maxP - minP
              
              setMovementProgress(Math.min(100, (variance / 15) * 100))
              setHint("Nod your head up and down slowly")

              if (variance > 15) { // At least 15 degrees of pitch variance
                setTimeout(() => {
                   if (step === "movement-1") setStep("movement-2")
                   else void finishSequence()
                }, 500)
              }
            } else if (mType === "shake") {
              const yaws = recent.map(h => h.yaw)
              const minY = Math.min(...yaws)
              const maxY = Math.max(...yaws)
              const variance = maxY - minY
              
              setMovementProgress(Math.min(100, (variance / 30) * 100))
              setHint("Rotate your head left and right slowly")

              if (variance > 30) { // At least 30 degrees of yaw variance
                setTimeout(() => {
                   if (step === "movement-1") setStep("movement-2")
                   else void finishSequence()
                }, 500)
              }
            }
          }
        } else {
           setHint("Face not clearly detected. Please center your face.")
        }
      } catch (_err) {
        setHint("Checking camera feed…")
      }
      
      processingRef.current = false
    }, 150) // ~6-7 frames per second is enough for basic tracking

    return () => clearInterval(timer)
  }, [step, movements])

  /* RENDERS */

  if (step === "intro" || step === "error") {
    return (
      <div className="bg-slate-50 border border-slate-200 rounded-2xl p-6 text-center shadow-inner">
        <div className={`w-16 h-16 rounded-full flex mx-auto items-center justify-center mb-4 ${step === "error" ? "bg-red-100" : "bg-blue-100"}`}>
          {step === "error" ? <ShieldCheck className="w-8 h-8 text-red-600" /> : <Camera className="w-8 h-8 text-blue-600" />}
        </div>
        <h3 className="text-lg font-bold text-slate-800 mb-2">Live Automated Verification</h3>
        <p className="text-sm text-slate-500 mb-6 max-w-[280px] mx-auto leading-relaxed">
          {step === "error" ? errorMsg : "Verify your identity using your device's camera. Ensure you are in a well-lit area."}
        </p>
        <Button onClick={startCamera} className="w-full max-w-xs bg-blue-600 hover:bg-blue-700 py-6 text-base rounded-xl">
          {step === "error" ? "Retry Camera" : "Launch Camera Stream"}
        </Button>
      </div>
    )
  }

  if (step === "success" || isSubmitting) {
    return (
      <div className="bg-slate-50 border border-emerald-100 rounded-2xl p-8 text-center shadow-inner flex flex-col items-center justify-center min-h-[300px]">
        <div className="w-20 h-20 bg-emerald-100 rounded-full flex items-center justify-center mb-4 kyc-pulse">
           <CheckCircle2 className="w-10 h-10 text-emerald-600" />
        </div>
        <h3 className="text-xl font-bold text-slate-800 mb-1">Frames Captured Securely</h3>
        <p className="text-sm text-slate-500">Processing facial data with AI...</p>
      </div>
    )
  }

  const isTracking = step === "blink-check" || step === "movement-1" || step === "movement-2"

  return (
    <div className="relative rounded-2xl overflow-hidden bg-black shadow-lg flex flex-col min-h-[380px]">
      <canvas ref={canvasRef} className="hidden" />

      {/* Video Feed */}
      <video 
        ref={videoRef} 
        muted 
        autoPlay
        playsInline 
        className="absolute inset-0 w-full h-full object-cover" 
      />

      {/* Top HUD */}
      <div className="absolute top-0 inset-x-0 p-4 bg-gradient-to-b from-black/80 to-transparent z-10">
        <div className="flex space-x-1.5 justify-center mt-1">
            <div className={`w-10 h-1.5 rounded-full transition-colors ${step === "blink-check" || step === "movement-1" || step === "movement-2" ? "bg-blue-500" : "bg-slate-500"}`} />
            <div className={`w-10 h-1.5 rounded-full transition-colors ${step === "movement-1" || step === "movement-2" ? "bg-blue-500" : "bg-slate-500/50"}`} />
            <div className={`w-10 h-1.5 rounded-full transition-colors ${step === "movement-2" ? "bg-blue-500" : "bg-slate-500/50"}`} />
        </div>
      </div>

      {/* Center UI */}
      <div className="flex-1 flex flex-col items-center justify-center z-10 pointer-events-auto px-4 mt-8">
        
        {/* Animated Directions Box */}
        <div className="bg-black/50 backdrop-blur-md border border-white/10 p-4 rounded-3xl w-full max-w-[260px] text-center shadow-2xl mb-6">
          {step === "ready" && (
            <div className="animate-in fade-in zoom-in duration-500 flex flex-col items-center">
               <h2 className="text-white text-lg font-bold mb-3">Position Your Face</h2>
               <Button onClick={() => setStep("blink-check")} className="w-full bg-blue-600 hover:bg-blue-700 text-white rounded-xl">
                 Ready? Start
               </Button>
            </div>
          )}
          {step === "blink-check" && (
            <div className="animate-in fade-in zoom-in duration-500">
               <ScanFace className="w-10 h-10 text-blue-400 mx-auto mb-2 animate-pulse" />
               <h2 className="text-white text-lg font-bold mb-1">Blink Naturally</h2>
               <p className="text-white/70 text-xs">Blinks detected: {blinksCount} / 2</p>
            </div>
          )}
          {step === "movement-1" && (
            <div className="animate-in fade-in duration-500">
               <Activity className="w-10 h-10 text-emerald-400 mx-auto mb-2 animate-bounce" />
               <h2 className="text-white text-lg font-bold mb-1">
                 {movements[0] === "nod" ? "Nod Your Head" : "Shake Head L/R"}
               </h2>
               <div className="w-full bg-white/20 h-2 rounded-full mt-3 overflow-hidden">
                 <div className="bg-emerald-400 h-full transition-all duration-300" style={{ width: `${movementProgress}%` }} />
               </div>
            </div>
          )}
          {step === "movement-2" && (
            <div className="animate-in fade-in duration-500">
               <Activity className="w-10 h-10 text-emerald-400 mx-auto mb-2 animate-bounce" />
               <h2 className="text-white text-lg font-bold mb-1">
                 {movements[1] === "nod" ? "Nod Your Head" : "Shake Head L/R"}
               </h2>
               <div className="w-full bg-white/20 h-2 rounded-full mt-3 overflow-hidden">
                 <div className="bg-emerald-400 h-full transition-all duration-300" style={{ width: `${movementProgress}%` }} />
               </div>
            </div>
          )}
        </div>

        {/* Status Hint */}
        {isTracking && (
          <div className="mt-4 text-sm font-medium text-white/90 bg-black/60 backdrop-blur-md border border-white/10 px-4 py-2.5 rounded-2xl max-w-[280px] text-center shadow-lg">
            {hint || "Detecting face…"}
          </div>
        )}

        {/* Debug Info */}
        {isTracking && (
          <div className="mt-3 text-[10px] text-white/50 bg-black/40 px-3 py-1.5 rounded-lg max-w-[280px] text-center font-mono">
            {debug.faceDetected ? `EAR: ${debug.ear?.toFixed(2)} | P: ${debug.pitch?.toFixed(1)} | Y: ${debug.yaw?.toFixed(1)}` : "No face detected"}
            {debug.error ? ` | Err: ${debug.error}` : ""}
          </div>
        )}

      </div>
    </div>
  )
}
