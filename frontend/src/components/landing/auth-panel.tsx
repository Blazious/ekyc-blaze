"use client"

import { zodResolver } from "@hookform/resolvers/zod"
import { useMutation } from "@tanstack/react-query"
import { Lock, UserPlus, Mail, Phone, User } from "lucide-react"
import { useRouter } from "next/navigation"
import { useState } from "react"
import { useForm } from "react-hook-form"
import { z } from "zod"

import { apiPost } from "@/lib/api-client"
import { cn } from "@/lib/utils"
import { Button } from "@/components/ui/button"
import { Card, CardDescription, CardTitle } from "@/components/ui/card"
import { Input } from "@/components/ui/input"

const loginSchema = z.object({
  email: z.email("Enter a valid email address."),
  password: z.string().min(6, "Password must be at least 6 characters.")
})

const signupSchema = z.object({
  full_name: z.string().min(3, "Enter the customer's full name."),
  phone_number: z.string().min(8, "Enter a valid phone number."),
  email: z.email("Enter a valid email address."),
  password: z.string().min(6, "Password must be at least 6 characters.")
})

type LoginValues = z.infer<typeof loginSchema>
type SignupValues = z.infer<typeof signupSchema>

export function AuthPanel() {
  const router = useRouter()
  const [mode, setMode] = useState<"login" | "signup">(() => {
    if (typeof window === "undefined") return "login"
    return new URLSearchParams(window.location.search).get("auth") === "signup"
      ? "signup"
      : "login"
  })
  const [feedback, setFeedback] = useState<string | null>(null)

  const loginForm = useForm<LoginValues>({
    resolver: zodResolver(loginSchema),
    defaultValues: {
      email: "",
      password: ""
    }
  })

  const signupForm = useForm<SignupValues>({
    resolver: zodResolver(signupSchema),
    defaultValues: {
      full_name: "",
      phone_number: "",
      email: "",
      password: ""
    }
  })

  const loginMutation = useMutation({
    mutationFn: (values: LoginValues) => apiPost("/api/auth/login", values),
    onSuccess: () => {
      router.push("/dashboard")
      router.refresh()
    },
    onError: (error: Error) => setFeedback(error.message)
  })

  const signupMutation = useMutation({
    mutationFn: (values: SignupValues) => apiPost("/api/auth/signup", values),
    onSuccess: () => {
      router.push("/dashboard")
      router.refresh()
    },
    onError: (error: Error) => setFeedback(error.message)
  })

  return (
    <Card className="border-slate-200 bg-white p-0 shadow-2xl shadow-blue-900/5">
      <div className="flex items-center gap-2 border-b border-slate-100 p-2 bg-slate-50 rounded-t-xl">
        <button
          type="button"
          onClick={() => {
            setFeedback(null)
            setMode("login")
          }}
          className={cn(
            "flex-1 rounded-xl px-4 py-3 text-sm font-semibold transition-all duration-200",
            mode === "login" 
              ? "bg-white text-blue-600 shadow-sm border border-slate-200/50" 
              : "text-slate-600 hover:bg-slate-100 hover:text-slate-900"
          )}
        >
          Sign in
        </button>
        <button
          type="button"
          onClick={() => {
            setFeedback(null)
            setMode("signup")
          }}
          className={cn(
            "flex-1 rounded-xl px-4 py-3 text-sm font-semibold transition-all duration-200",
            mode === "signup" 
              ? "bg-white text-blue-600 shadow-sm border border-slate-200/50" 
              : "text-slate-600 hover:bg-slate-100 hover:text-slate-900"
          )}
        >
          Create account
        </button>
      </div>

      <div className="space-y-6 p-8">
        <div className="space-y-2">
          <CardTitle className="text-2xl font-bold text-slate-900">
            {mode === "login" ? "Welcome Back" : "Start Your Journey"}
          </CardTitle>
          <CardDescription className="text-slate-600">
            {mode === "login"
              ? "Sign in to continue your secure KYC verification"
              : "Create an account to begin your identity verification process"}
          </CardDescription>
        </div>

        {mode === "login" ? (
          <form
            className="space-y-4"
            onSubmit={loginForm.handleSubmit((values) => {
              setFeedback(null)
              loginMutation.mutate(values)
            })}
          >
            <div className="space-y-2">
              <label className="text-sm font-semibold text-slate-700 flex items-center gap-2">
                <Mail className="h-4 w-4 text-blue-600" />
                Email Address
              </label>
              <Input 
                type="email"
                placeholder="your@email.com" 
                className="bg-slate-50 border-slate-200 text-slate-900 focus-visible:ring-blue-600"
                {...loginForm.register("email")} 
              />
              {loginForm.formState.errors.email && (
                <p className="text-xs text-rose-500">{loginForm.formState.errors.email.message}</p>
              )}
            </div>

            <div className="space-y-2">
              <label className="text-sm font-semibold text-slate-700 flex items-center gap-2">
                <Lock className="h-4 w-4 text-blue-600" />
                Password
              </label>
              <Input 
                type="password" 
                placeholder="••••••••" 
                className="bg-slate-50 border-slate-200 text-slate-900 focus-visible:ring-blue-600"
                {...loginForm.register("password")} 
              />
              {loginForm.formState.errors.password && (
                <p className="text-xs text-rose-500">{loginForm.formState.errors.password.message}</p>
              )}
            </div>

            {feedback && <p className="text-xs text-rose-600 bg-rose-50 border border-rose-200 rounded-lg p-3">{feedback}</p>}

            <Button 
              className="w-full bg-blue-600 hover:bg-blue-700 text-white" 
              type="submit" 
              disabled={loginMutation.isPending}
            >
              <Lock className="mr-2 h-4 w-4" />
              {loginMutation.isPending ? "Signing in..." : "Sign In"}
            </Button>
          </form>
        ) : (
          <form
            className="space-y-4"
            onSubmit={signupForm.handleSubmit((values) => {
              setFeedback(null)
              signupMutation.mutate(values)
            })}
          >
            <div className="space-y-2">
              <label className="text-sm font-semibold text-slate-700 flex items-center gap-2">
                <User className="h-4 w-4 text-blue-600" />
                Full Name
              </label>
              <Input 
                placeholder="John Doe" 
                className="bg-slate-50 border-slate-200 text-slate-900 focus-visible:ring-blue-600"
                {...signupForm.register("full_name")} 
              />
              {signupForm.formState.errors.full_name && (
                <p className="text-xs text-rose-500">{signupForm.formState.errors.full_name.message}</p>
              )}
            </div>

            <div className="space-y-2">
              <label className="text-sm font-semibold text-slate-700 flex items-center gap-2">
                <Phone className="h-4 w-4 text-blue-600" />
                Phone Number
              </label>
              <Input 
                placeholder="+1234567890" 
                className="bg-slate-50 border-slate-200 text-slate-900 focus-visible:ring-blue-600"
                {...signupForm.register("phone_number")} 
              />
              {signupForm.formState.errors.phone_number && (
                <p className="text-xs text-rose-500">{signupForm.formState.errors.phone_number.message}</p>
              )}
            </div>

            <div className="space-y-2">
              <label className="text-sm font-semibold text-slate-700 flex items-center gap-2">
                <Mail className="h-4 w-4 text-blue-600" />
                Email Address
              </label>
              <Input 
                type="email" 
                placeholder="your@email.com" 
                className="bg-slate-50 border-slate-200 text-slate-900 focus-visible:ring-blue-600"
                {...signupForm.register("email")} 
              />
              {signupForm.formState.errors.email && (
                <p className="text-xs text-rose-500">{signupForm.formState.errors.email.message}</p>
              )}
            </div>

            <div className="space-y-2">
              <label className="text-sm font-semibold text-slate-700 flex items-center gap-2">
                <Lock className="h-4 w-4 text-blue-600" />
                Password
              </label>
              <Input 
                type="password" 
                placeholder="••••••••" 
                className="bg-slate-50 border-slate-200 text-slate-900 focus-visible:ring-blue-600"
                {...signupForm.register("password")} 
              />
              {signupForm.formState.errors.password && (
                <p className="text-xs text-rose-500">{signupForm.formState.errors.password.message}</p>
              )}
            </div>

            {feedback && <p className="text-xs text-rose-600 bg-rose-50 border border-rose-200 rounded-lg p-3">{feedback}</p>}

            <Button 
              className="w-full bg-blue-600 hover:bg-blue-700 text-white" 
              type="submit" 
              disabled={signupMutation.isPending}
            >
              <UserPlus className="mr-2 h-4 w-4" />
              {signupMutation.isPending ? "Creating account..." : "Create Account"}
            </Button>
          </form>
        )}

        <div className="rounded-xl border border-blue-100 bg-blue-50 p-4 text-sm text-slate-700">
          <p className="flex items-start gap-2">
            <span className="text-blue-600 font-bold mt-0.5">ℹ️</span>
            <span>Admin teams can access the review dashboard after signing in.</span>
          </p>
        </div>
      </div>
    </Card>
  )
}
