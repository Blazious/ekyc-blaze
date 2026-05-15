import { NextResponse } from "next/server"

import {
  getSessionToken,
  orchestratorUrl,
  proxyFormRequest
} from "@/lib/server/backend"

export async function POST(request: Request) {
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
    url: orchestratorUrl("/kyc/submit-document"),
    formData,
    token
  })

  return NextResponse.json(payload, { status: response.status })
}
