import { ArrowRight, Fingerprint, ShieldCheck, Smartphone, Lock, Zap, Users, Shield } from "lucide-react"
import Link from "next/link"
import Image from "next/image"

import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { CinematicWorkflow } from "@/components/landing/cinematic-workflow"

const features = [
  {
    icon: Smartphone,
    title: "Mobile-First Design",
    body: "Optimized experience on all devices with intuitive navigation and fast performance."
  },
  {
    icon: Fingerprint,
    title: "Biometric Verification",
    body: "Secure face matching and identity verification with advanced AI algorithms."
  },
  {
    icon: ShieldCheck,
    title: "Multi-Signal Verification",
    body: "OCR, face match, M-Pesa, OTP, device trust, and profile checks in one flow."
  },
  {
    icon: Lock,
    title: "Enterprise Security",
    body: "Bank-grade encryption and compliance with international KYC standards."
  },
  {
    icon: Zap,
    title: "Instant Processing",
    body: "Real-time verification results with automated decision making."
  },
  {
    icon: Users,
    title: "Manual Review Ready",
    body: "Dedicated admin workspace for human review and escalations."
  }
]

const faqs = [
  {
    question: "How long does the verification process take?",
    answer: "The entire process is fully automated and typically takes less than 30 seconds from document upload to final decision."
  },
  {
    question: "What types of ID documents are supported?",
    answer: "Our OCR engine supports government-issued ID cards, passports, and driving licenses from over 150 countries worldwide."
  },
  {
    question: "Is my customers' personal data secure?",
    answer: "Absolutely. We use bank-grade AES-256 encryption. Data is processed securely, not used for training models, and complies with strict GDPR regulations."
  },
  {
    question: "What happens if a verification fails?",
    answer: "If the automated verification fails due to blurriness, glare, or mismatched data, the user can instantly retry. Persistent failures are automatically escalated to the Manual Review Board for your team."
  }
]

export default function HomePage() {
  return (
    <main className="min-h-screen bg-slate-50 overflow-hidden text-slate-900">
      {/* Navbar (Simple) */}
      <nav className="w-full py-6 px-4 sm:px-6 lg:px-8 border-b border-slate-200 bg-white">
        <div className="max-w-7xl mx-auto flex justify-between items-center">
          <div className="flex items-center gap-2">
            <Shield className="w-8 h-8 text-blue-600" />
            <span className="text-xl font-bold text-slate-900">SecureKYC</span>
          </div>
          <div className="flex gap-4">
            <Link href="/auth?auth=login">
              <Button variant="ghost" className="text-slate-600">Sign In</Button>
            </Link>
            <Link href="/auth?auth=signup">
              <Button className="bg-blue-600 hover:bg-blue-700 text-white">Get Started</Button>
            </Link>
          </div>
        </div>
      </nav>

      {/* Hero Section */}
      <section className="relative flex items-center justify-center px-4 py-20 sm:px-6 lg:px-8 bg-white">
        {/* Animated Background Blob */}
        <div className="absolute top-0 right-0 -translate-y-12 translate-x-1/3">
          <div className="w-[800px] h-[800px] bg-blue-50 rounded-full blur-3xl opacity-60 pointer-events-none"></div>
        </div>

        <div className="relative z-10 max-w-7xl mx-auto">
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-16 items-center">
            {/* Left Column - Content */}
            <div className="space-y-8 animate-fade-in-up">
              <div className="space-y-4">
                <Badge className="w-fit bg-blue-100 text-blue-700 hover:bg-blue-200 border-0">
                  🚀 Advanced KYC Verification
                </Badge>
                <h1 className="text-5xl sm:text-6xl lg:text-7xl font-extrabold leading-tight text-slate-900 tracking-tight">
                  Secure Customer <span className="text-transparent bg-clip-text bg-gradient-to-r from-blue-600 to-cyan-500">Onboarding</span>
                </h1>
                <p className="text-lg text-slate-600 leading-relaxed max-w-xl">
                  Enterprise-grade identity verification combining face recognition, document OCR, and multi-signal fraud detection. Experience seamless KYC in minutes, not days.
                </p>
              </div>

              <div className="flex flex-wrap gap-4">
                <Link href="/auth?auth=signup">
                  <Button size="lg" className="bg-blue-600 hover:bg-blue-700 text-white group shadow-xl shadow-blue-500/20">
                    Start Verifying Now
                    <ArrowRight className="ml-2 h-5 w-5 group-hover:translate-x-1 transition-transform" />
                  </Button>
                </Link>
              </div>

              {/* Stats */}
              <div className="grid grid-cols-3 gap-6 pt-10 border-t border-slate-200">
                <div>
                  <div className="text-3xl font-bold text-slate-900">99.9%</div>
                  <p className="text-sm text-slate-500 mt-2 font-medium">Accuracy Rate</p>
                </div>
                <div>
                  <div className="text-3xl font-bold text-slate-900">&lt;30s</div>
                  <p className="text-sm text-slate-500 mt-2 font-medium">Processing Time</p>
                </div>
                <div>
                  <div className="text-3xl font-bold text-slate-900">24/7</div>
                  <p className="text-sm text-slate-500 mt-2 font-medium">Availability</p>
                </div>
              </div>
            </div>

            {/* Right Column - Cinematic Animation */}
            <div className="animate-slide-in-right relative w-full flex items-center justify-center">
              <CinematicWorkflow />
            </div>
          </div>
        </div>
      </section>

      {/* Features Section */}
      <section id="features" className="relative py-24 px-4 sm:px-6 lg:px-8 bg-slate-50">
        <div className="relative z-10 max-w-7xl mx-auto">
          <div className="text-center mb-16">
            <h2 className="text-4xl sm:text-5xl font-bold mt-6 text-slate-900">
              Powerful Verification Features
            </h2>
            <p className="text-slate-600 text-lg mt-4 max-w-2xl mx-auto">
              Everything you need for secure and efficient customer onboarding, accessible from any device.
            </p>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-8">
            {features.map((feature, idx) => {
              const Icon = feature.icon
              return (
                <div 
                  key={idx}
                  className="group relative p-8 rounded-2xl border border-slate-200 bg-white hover:border-blue-300 transition-all duration-300 hover:shadow-xl hover:shadow-blue-500/5 hover:-translate-y-1"
                >
                  <div className="relative z-10">
                    <div className="w-14 h-14 bg-blue-50 rounded-xl flex items-center justify-center mb-6 text-blue-600 group-hover:bg-blue-600 group-hover:text-white transition-colors duration-300">
                       <Icon className="h-7 w-7" />
                    </div>
                    <h3 className="text-xl font-bold text-slate-900 mb-3">{feature.title}</h3>
                    <p className="text-slate-600 leading-relaxed font-medium">{feature.body}</p>
                  </div>
                </div>
              )
            })}
          </div>
        </div>
      </section>

      {/* FAQ Section */}
      <section className="relative py-24 px-4 sm:px-6 lg:px-8 bg-white border-t border-slate-200">
        <div className="max-w-4xl mx-auto">
          <div className="text-center mb-16">
            <h2 className="text-3xl sm:text-4xl font-bold text-slate-900">
              Frequently Asked Questions
            </h2>
            <p className="text-slate-600 mt-4 text-lg">Everything you need to know about the platform.</p>
          </div>
          
          <div className="space-y-6">
            {faqs.map((faq, i) => (
              <div key={i} className="p-6 rounded-2xl bg-slate-50 border border-slate-100 hover:border-slate-200 transition-colors">
                <h3 className="text-lg font-bold text-slate-900 mb-2">{faq.question}</h3>
                <p className="text-slate-600 leading-relaxed">{faq.answer}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* CTA Section (Dark & Blurred Background) */}
      <section className="relative py-32 px-4 sm:px-6 lg:px-8 overflow-hidden bg-slate-950">
        {/* Abstract blurred background picture */}
        <div className="absolute inset-0 z-0">
          <Image 
            src="https://images.unsplash.com/photo-1618005182384-a83a8bd57fbe?q=80&w=2564&auto=format&fit=crop" 
            alt="Abstract Background" 
            fill 
            className="object-cover opacity-20 mix-blend-screen grayscale blur-sm"
          />
          <div className="absolute inset-0 bg-gradient-to-t from-slate-950 via-slate-900/80 to-transparent"></div>
          <div className="absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 w-[800px] h-[800px] bg-blue-600/20 rounded-full blur-[120px]"></div>
        </div>

        <div className="relative z-10 max-w-4xl mx-auto text-center">
          <h2 className="text-4xl sm:text-5xl font-bold mb-6 text-white drop-shadow-sm">
            Ready to Streamline Your KYC Process?
          </h2>
          <p className="text-slate-300 text-lg mb-10 leading-relaxed max-w-2xl mx-auto">
            Join leading companies using our advanced verification platform to ensure compliance and prevent fraud.
          </p>
          <Link href="/auth?auth=signup">
            <Button size="lg" className="mx-auto group bg-blue-600 hover:bg-blue-500 text-white shadow-2xl shadow-blue-500/20 px-8 py-6 text-lg rounded-xl border border-blue-400/20">
              Create an Account
              <ArrowRight className="ml-3 h-6 w-6 group-hover:translate-x-1 transition-transform" />
            </Button>
          </Link>
        </div>
      </section>
    </main>
  )
}
