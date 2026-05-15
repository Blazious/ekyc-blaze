import { NextResponse } from "next/server"

import {
  SESSION_COOKIE,
  authServiceUrl,
  proxyJsonRequest
} from "@/lib/server/backend"

export async function POST(request: Request) {
  const body = await request.json()
  const { response, payload } = await proxyJsonRequest({
    url: authServiceUrl("/auth/signup"),
    method: "POST",
    body
  })

  const nextResponse = NextResponse.json(
    response.ok
      ? {
          user_id: payload.user_id,
          email: payload.email,
          token_type: payload.token_type
        }
      : payload,
    { status: response.status }
  )

  if (response.ok && payload.access_token) {
    nextResponse.cookies.set(SESSION_COOKIE, payload.access_token, {
      httpOnly: true,
      sameSite: "lax",
      secure: process.env.NODE_ENV === "production",
      path: "/",
      maxAge: 60 * 60 * 24
    })
  }

  return nextResponse
}
