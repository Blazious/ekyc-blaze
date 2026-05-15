import { NextResponse } from "next/server"

import {
  getSessionToken,
  orchestratorUrl,
  proxyJsonRequest
} from "@/lib/server/backend"

export async function POST() {
  const token = await getSessionToken()
  if (!token) {
    return NextResponse.json({ detail: "Not authenticated." }, { status: 401 })
  }

  const { response, payload } = await proxyJsonRequest({
    url: orchestratorUrl("/kyc/reset"),
    method: "POST",
    body: {},
    token,
  })

  return NextResponse.json(payload, { status: response.status })
}
