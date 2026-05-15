import { NextResponse } from "next/server"

import { faceServiceUrl, getSessionToken, proxyFormRequest } from "@/lib/server/backend"

export async function POST(request: Request) {
  // Keep the same auth behavior as other /api/kyc/* endpoints.
  const token = await getSessionToken()
  if (!token) {
    return NextResponse.json({ detail: "Not authenticated." }, { status: 401 })
  }

  const incoming = await request.formData()
  const formData = new FormData()
  for (const [key, value] of incoming.entries()) {
    formData.append(key, value)
  }

  const { response, payload } = await proxyFormRequest({
    url: faceServiceUrl("/analyze-frame"),
    formData,
    token: null
  })

  return NextResponse.json(payload, { status: response.status })
}

