import { cookies } from "next/headers"

export const SESSION_COOKIE = "kyc_access_token"

export function authServiceUrl(path: string) {
  const baseUrl = process.env.AUTH_SERVICE_URL ?? "http://localhost:8010"
  return `${baseUrl}${path}`
}

export function orchestratorUrl(path: string) {
  const baseUrl = process.env.KYC_ORCHESTRATOR_URL ?? "http://localhost:8000"
  return `${baseUrl}${path}`
}

export function faceServiceUrl(path: string) {
  const baseUrl = process.env.FACE_SERVICE_URL ?? "http://localhost:8002"
  return `${baseUrl}${path}`
}

export async function getSessionToken() {
  return (await cookies()).get(SESSION_COOKIE)?.value ?? null
}

export async function parseBackendResponse(response: Response) {
  const contentType = response.headers.get("content-type") ?? ""
  if (contentType.includes("application/json")) {
    return await response.json()
  }

  const text = await response.text()
  return text ? { message: text } : {}
}

export async function proxyJsonRequest({
  url,
  method = "GET",
  body,
  token
}: {
  url: string
  method?: string
  body?: unknown
  token?: string | null
}) {
  const headers = new Headers()
  headers.set("Accept", "application/json")
  if (body !== undefined) {
    headers.set("Content-Type", "application/json")
  }
  if (token) {
    headers.set("Authorization", `Bearer ${token}`)
  }

  const response = await fetch(url, {
    method,
    headers,
    body: body === undefined ? undefined : JSON.stringify(body),
    cache: "no-store"
  })

  return {
    response,
    payload: await parseBackendResponse(response)
  }
}

export async function proxyFormRequest({
  url,
  formData,
  token
}: {
  url: string
  formData: FormData
  token?: string | null
}) {
  const headers = new Headers()
  if (token) {
    headers.set("Authorization", `Bearer ${token}`)
  }

  const response = await fetch(url, {
    method: "POST",
    headers,
    body: formData,
    cache: "no-store"
  })

  return {
    response,
    payload: await parseBackendResponse(response)
  }
}
