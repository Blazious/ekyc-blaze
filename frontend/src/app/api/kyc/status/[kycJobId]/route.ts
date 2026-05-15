import { NextResponse } from "next/server"

import {
  getSessionToken,
  orchestratorUrl,
  proxyJsonRequest
} from "@/lib/server/backend"

export async function GET(
  _request: Request,
  { params }: { params: Promise<{ kycJobId: string }> }
) {
  const token = await getSessionToken()
  if (!token) {
    return NextResponse.json({ detail: "Not authenticated." }, { status: 401 })
  }

  const { kycJobId } = await params
  const { response, payload } = await proxyJsonRequest({
    url: orchestratorUrl(`/kyc/status/${kycJobId}`),
    token
  })

  return NextResponse.json(payload, { status: response.status })
}
