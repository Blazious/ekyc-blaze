"use client"

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { ShieldAlert, ShieldCheck, SlidersHorizontal, LoaderCircle, CheckCircle2, AlertTriangle, Clock, Zap, User } from "lucide-react"
import { useDeferredValue, useMemo, useState } from "react"
import Link from "next/link"

import { apiGet, apiPost } from "@/lib/api-client"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Card, CardDescription, CardTitle } from "@/components/ui/card"
import { Input } from "@/components/ui/input"
import { Textarea } from "@/components/ui/textarea"

type SignalSummary = {
  signal_type: string
  status: string
  score_awarded: number
  completed: boolean
  details: string
  result_data: Record<string, unknown>
}

type AdminReview = {
  kyc_job_id: string
  applicant: string
  risk_band: "high" | "medium" | "low" | string
  score: number | null
  status: string
  reason: string
  submitted_at: string
  notes: string[]
  signals: SignalSummary[]
}

const riskConfig: Record<string, { color: string; icon: string; label: string }> = {
  high: { color: "from-rose-500/20 to-rose-600/20 border-rose-500/30", icon: "🚨", label: "HIGH RISK" },
  medium: { color: "from-amber-500/20 to-amber-600/20 border-amber-500/30", icon: "⚠️", label: "MEDIUM RISK" },
  low: { color: "from-green-500/20 to-green-600/20 border-green-500/30", icon: "✅", label: "LOW RISK" }
}

export function ReviewBoard() {
  const queryClient = useQueryClient()
  const [activeCaseId, setActiveCaseId] = useState<string | null>(null)
  const [query, setQuery] = useState("")
  const [riskFilter, setRiskFilter] = useState<string | "all">("all")
  const [noteDraft, setNoteDraft] = useState("")

  const reviewsQuery = useQuery({
    queryKey: ["admin-reviews"],
    queryFn: () => apiGet<AdminReview[]>("/api/admin/reviews"),
    refetchInterval: 15000
  })

  const deferredQuery = useDeferredValue(query)

  const filteredCases = useMemo(() => {
    const cases = reviewsQuery.data ?? []
    return cases.filter((item) => {
      const matchesQuery =
        !deferredQuery ||
        item.applicant.toLowerCase().includes(deferredQuery.toLowerCase()) ||
        item.kyc_job_id.toLowerCase().includes(deferredQuery.toLowerCase())
      const matchesRisk = riskFilter === "all" || item.risk_band === riskFilter
      return matchesQuery && matchesRisk
    })
  }, [reviewsQuery.data, deferredQuery, riskFilter])

  const activeCase = useMemo(() => {
    if (activeCaseId) {
      return filteredCases.find((item) => item.kyc_job_id === activeCaseId) ?? filteredCases[0] ?? null
    }
    return filteredCases[0] ?? null
  }, [filteredCases, activeCaseId])

  const resolveMutation = useMutation({
    mutationFn: (decision: "approved" | "rejected") =>
      apiPost("/api/admin/resolve", {
        kyc_job_id: activeCase?.kyc_job_id,
        decision,
        note: noteDraft
      }),
    onSuccess: () => {
      setNoteDraft("")
      queryClient.invalidateQueries({ queryKey: ["admin-reviews"] })
    }
  })

  return (
    <div className="min-h-screen">
      {/* Background gradients */}
      <div className="fixed inset-0 overflow-hidden pointer-events-none">
        <div className="absolute top-0 right-0 w-96 h-96 bg-blue-500/10 rounded-full blur-3xl"></div>
        <div className="absolute bottom-0 left-1/4 w-96 h-96 bg-purple-500/10 rounded-full blur-3xl"></div>
      </div>

      <div className="relative z-10 mx-auto grid max-w-7xl gap-8 px-4 py-8 sm:px-6 lg:grid-cols-[380px_1fr] lg:px-8">
        {/* Sidebar - Queue */}
        <div className="space-y-6">
          <div className="space-y-2">
            <Link href="/dashboard">
              <Button variant="ghost" size="sm">← Back to Dashboard</Button>
            </Link>
            <h1 className="text-3xl font-bold text-transparent bg-clip-text bg-gradient-to-r from-blue-300 to-cyan-300">
              Review Queue
            </h1>
            <p className="text-slate-300">Manage pending KYC applications</p>
          </div>

          <Card className="sticky top-8">
            <div className="flex items-center justify-between gap-2 mb-4">
              <CardTitle className="text-lg">Pending Cases</CardTitle>
              {reviewsQuery.isFetching && (
                <LoaderCircle className="h-4 w-4 animate-spin text-blue-400" />
              )}
            </div>

            {/* Search */}
            <div className="space-y-3 mb-4">
              <Input
                value={query}
                onChange={(event) => setQuery(event.target.value)}
                placeholder="🔍 Search by name or ID"
              />
              
              <select
                value={riskFilter}
                onChange={(event) => setRiskFilter(event.target.value)}
                className="w-full rounded-xl border border-slate-600/50 bg-slate-800/50 px-4 py-3 text-sm text-slate-100 outline-none focus:border-blue-500"
              >
                <option value="all">📋 All risk levels</option>
                <option value="high">🚨 High risk</option>
                <option value="medium">⚠️ Medium risk</option>
                <option value="low">✅ Low risk</option>
              </select>
            </div>

            {/* Case List */}
            <div className="space-y-2 max-h-[calc(100vh-400px)] overflow-y-auto">
              {reviewsQuery.isLoading ? (
                <div className="py-12 text-center">
                  <LoaderCircle className="mx-auto h-6 w-6 animate-spin text-blue-400" />
                  <p className="mt-4 text-xs font-semibold text-slate-400">Loading cases...</p>
                </div>
              ) : filteredCases.length > 0 ? (
                filteredCases.map((item) => {
                  const riskConfig_ = riskConfig[item.risk_band] || riskConfig.low
                  const isActive = item.kyc_job_id === activeCase?.kyc_job_id
                  
                  return (
                    <button
                      key={item.kyc_job_id}
                      type="button"
                      onClick={() => setActiveCaseId(item.kyc_job_id)}
                      className={`w-full text-left p-4 rounded-xl border-2 transition-all ${
                        isActive
                          ? "border-blue-500 bg-blue-500/10 shadow-lg shadow-blue-500/20"
                          : "border-slate-600/30 bg-slate-800/30 hover:bg-slate-800/50 hover:border-slate-500/50"
                      }`}
                    >
                      <div className="flex items-start justify-between gap-2">
                        <div className="flex-1 min-w-0">
                          <div className="flex items-center gap-2">
                            <User className="h-4 w-4 flex-shrink-0 text-blue-300" />
                            <p className="font-semibold text-white truncate">{item.applicant}</p>
                          </div>
                          <p className="text-xs text-slate-400 mt-1 font-mono">{item.kyc_job_id.substring(0, 12)}...</p>
                        </div>
                        <Badge className="flex-shrink-0 text-xs">{riskConfig_.label}</Badge>
                      </div>
                      <p className="mt-2 text-sm text-slate-300 line-clamp-2">{item.reason}</p>
                      <p className="mt-2 text-xs text-slate-400">
                        {new Date(item.submitted_at).toLocaleDateString()}
                      </p>
                    </button>
                  )
                })
              ) : (
                <div className="py-12 text-center text-sm text-slate-400">
                  No pending reviews found.
                </div>
              )}
            </div>
          </Card>
        </div>

        {/* Main Content - Case Details */}
        <div className="space-y-6">
          {activeCase ? (
            <>
              {/* Header Card */}
              <Card className={`bg-gradient-to-br ${riskConfig[activeCase.risk_band]?.color || riskConfig.low.color} border-2`}>
                <div className="flex items-start justify-between gap-4">
                  <div className="flex-1">
                    <div className="flex items-center gap-3">
                      <span className="text-4xl">{riskConfig[activeCase.risk_band]?.icon || "❓"}</span>
                      <div>
                        <Badge className="mb-2">{riskConfig[activeCase.risk_band]?.label || "UNKNOWN"}</Badge>
                        <h2 className="text-3xl font-bold text-white">{activeCase.applicant}</h2>
                      </div>
                    </div>
                    <p className="mt-3 text-slate-200 max-w-2xl">{activeCase.reason}</p>
                  </div>
                  <div className="text-right flex-shrink-0">
                    <p className="text-xs text-slate-300 font-mono mb-2">{activeCase.kyc_job_id}</p>
                    <p className="text-xs text-slate-300">
                      {new Date(activeCase.submitted_at).toLocaleString()}
                    </p>
                  </div>
                </div>
              </Card>

              {/* Metrics */}
              <div className="grid grid-cols-3 gap-4">
                <Card className="!p-4">
                  <p className="text-xs font-semibold text-slate-400 uppercase">AI Score</p>
                  <p className="text-3xl font-bold text-transparent bg-clip-text bg-gradient-to-r from-blue-300 to-cyan-300 mt-2">
                    {activeCase.score ?? "N/A"}<span className="text-lg">/100</span>
                  </p>
                </Card>
                <Card className="!p-4">
                  <p className="text-xs font-semibold text-slate-400 uppercase">Status</p>
                  <p className="text-lg font-bold text-white mt-2 capitalize">{activeCase.status}</p>
                </Card>
                <Card className="!p-4">
                  <p className="text-xs font-semibold text-slate-400 uppercase">Risk Band</p>
                  <p className="text-lg font-bold text-white mt-2 uppercase">{activeCase.risk_band}</p>
                </Card>
              </div>

              {/* Signals Breakdown */}
              <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
                <Card>
                  <div className="flex items-center justify-between mb-4">
                    <CardTitle>Signal Analysis</CardTitle>
                    <Zap className="h-5 w-5 text-blue-400" />
                  </div>
                  <div className="space-y-3">
                    {activeCase.signals.map((signal) => {
                      const isPassed = signal.status === "passed"
                      return (
                        <div
                          key={signal.signal_type}
                          className={`p-4 rounded-lg border ${
                            isPassed
                              ? "bg-green-500/10 border-green-500/30"
                              : "bg-rose-500/10 border-rose-500/30"
                          }`}
                        >
                          <div className="flex items-start justify-between">
                            <div className="flex-1">
                              <p className="text-xs font-bold uppercase text-blue-300 tracking-wide">
                                {signal.signal_type.replace(/_/g, " ")}
                              </p>
                              <p className={`text-sm mt-1 font-semibold ${
                                isPassed ? "text-green-300" : "text-rose-300"
                              }`}>
                                {isPassed ? "✓ Passed" : "✗ Failed"}
                              </p>
                            </div>
                            <Badge className="flex-shrink-0">{signal.score_awarded} pts</Badge>
                          </div>
                          {signal.details && (
                            <p className="text-xs text-slate-300 mt-2">{signal.details}</p>
                          )}
                        </div>
                      )
                    })}
                  </div>
                </Card>

                {/* Decision Panel */}
                <Card>
                  <CardTitle className="mb-2">Make Decision</CardTitle>
                  <CardDescription className="mb-4">
                    Review the signals and make a final determination
                  </CardDescription>

                  <div className="space-y-4">
                    <Textarea
                      value={noteDraft}
                      onChange={(event) => setNoteDraft(event.target.value)}
                      placeholder="💬 Add internal notes or reason for your decision..."
                    />
                    
                    <div className="grid grid-cols-2 gap-3">
                      <Button
                        variant="primary"
                        onClick={() => resolveMutation.mutate("approved")}
                        disabled={resolveMutation.isPending}
                        className="!bg-gradient-to-r !from-green-500 !to-green-600"
                      >
                        {resolveMutation.isPending ? (
                          <>
                            <LoaderCircle className="mr-2 h-4 w-4 animate-spin" />
                            Processing...
                          </>
                        ) : (
                          <>
                            <CheckCircle2 className="mr-2 h-4 w-4" />
                            Approve
                          </>
                        )}
                      </Button>
                      <Button
                        variant="danger"
                        onClick={() => resolveMutation.mutate("rejected")}
                        disabled={resolveMutation.isPending}
                      >
                        {resolveMutation.isPending ? (
                          <>
                            <LoaderCircle className="mr-2 h-4 w-4 animate-spin" />
                            Processing...
                          </>
                        ) : (
                          <>
                            <AlertTriangle className="mr-2 h-4 w-4" />
                            Reject
                          </>
                        )}
                      </Button>
                    </div>
                  </div>
                </Card>
              </div>

              {/* Notes History */}
              {activeCase.notes.length > 0 && (
                <Card>
                  <CardTitle className="mb-4">Previous Notes</CardTitle>
                  <div className="space-y-3">
                    {activeCase.notes.map((note, idx) => (
                      <div key={idx} className="p-3 bg-slate-700/30 rounded-lg text-sm text-slate-300 border border-slate-600/50">
                        {note}
                      </div>
                    ))}
                  </div>
                </Card>
              )}
            </>
          ) : (
            <Card className="flex items-center justify-center min-h-96">
              <div className="text-center">
                <Clock className="h-12 w-12 text-slate-400 mx-auto mb-4" />
                <p className="text-xl font-semibold text-slate-300">Select a case to review</p>
                <p className="text-sm text-slate-400 mt-2">Choose an applicant from the queue to view their details</p>
              </div>
            </Card>
          )}
        </div>
      </div>
    </div>
  )
}


