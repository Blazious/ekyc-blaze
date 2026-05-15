import { NextResponse } from "next/server"

import { getSessionToken, orchestratorUrl } from "@/lib/server/backend"

export async function GET(
  _request: Request,
  { params }: { params: Promise<{ kycJobId: string }> }
) {
  const token = await getSessionToken()
  if (!token) {
    return NextResponse.json({ detail: "Not authenticated." }, { status: 401 })
  }

  const { kycJobId } = await params
  
  try {
    const res = await fetch(orchestratorUrl(`/kyc/report/${kycJobId}/download`), {
      headers: {
        Authorization: `Bearer ${token}`
      }
    })

    if (!res.ok) {
      const errorText = await res.text()
      return NextResponse.json({ detail: errorText }, { status: res.status })
    }

    const { headers } = res
    const contentType = headers.get("content-type") || "application/pdf"
    const disposition = headers.get("content-disposition") || 'attachment; filename="KYC_Report.pdf"'

    return new NextResponse(res.body, {
      status: 200,
      headers: {
        "Content-Type": contentType,
        "Content-Disposition": disposition,
      }
    })
  } catch (_error: unknown) {
    return NextResponse.json({ detail: "Failed to download report." }, { status: 500 })
  }
}
