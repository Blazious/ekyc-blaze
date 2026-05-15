import { NextResponse } from "next/server"

import {
  authServiceUrl,
  getSessionToken,
  proxyJsonRequest
} from "@/lib/server/backend"

export async function GET() {
  const token = await getSessionToken()
  if (!token) {
    return NextResponse.json({ detail: "Not authenticated." }, { status: 401 })
  }

  const { response, payload } = await proxyJsonRequest({
    url: authServiceUrl("/auth/me"),
    token
  })

  return NextResponse.json(payload, { status: response.status })
}
