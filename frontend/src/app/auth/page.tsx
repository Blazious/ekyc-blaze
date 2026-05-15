import { AuthPanel } from "@/components/landing/auth-panel"
import { Shield } from "lucide-react"
import Link from "next/link"
import Image from "next/image"

export default function AuthPage() {
  return (
    <div className="relative min-h-screen flex flex-col justify-center py-12 sm:px-6 lg:px-8 bg-slate-950 overflow-hidden">
      {/* Background Image */}
      <div className="absolute inset-0 z-0">
        <Image 
          src="https://images.unsplash.com/photo-1550751827-4bd374c3f58b?q=80&w=2500&auto=format&fit=crop"
          alt="Secure Verification Background"
          fill
          className="object-cover opacity-40 mix-blend-overlay"
          priority
        />
        <div className="absolute inset-0 bg-gradient-to-br from-slate-950/95 via-slate-900/80 to-blue-950/90"></div>
        {/* Glow effect behind the panel */}
        <div className="absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 w-[600px] h-[600px] bg-blue-600/10 rounded-full blur-[100px]"></div>
      </div>

      <div className="relative z-10 sm:mx-auto sm:w-full sm:max-w-md">
        <div className="flex justify-center">
          <Link href="/" className="flex items-center gap-2 transition-transform hover:scale-105">
            <Shield className="w-10 h-10 text-blue-500 drop-shadow-[0_0_15px_rgba(59,130,246,0.5)]" />
            <span className="text-3xl font-bold text-white tracking-tight">SecureKYC</span>
          </Link>
        </div>
        <h2 className="mt-6 text-center text-3xl font-extrabold text-white/90">
          Access your account
        </h2>
        <p className="mt-2 text-center text-sm text-slate-400">
          Bank-grade identity verification
        </p>
      </div>

      <div className="relative z-10 mt-8 sm:mx-auto sm:w-full sm:max-w-md drop-shadow-2xl">
        <AuthPanel />
      </div>
    </div>
  )
}
