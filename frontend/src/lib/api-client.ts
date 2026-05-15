import { safeJson } from "@/lib/utils"

const REQUEST_TIMEOUT_MS = 60000

function createTimeoutSignal() {
  const controller = new AbortController()
  const timeoutId = setTimeout(() => controller.abort(), REQUEST_TIMEOUT_MS)
  return {
    signal: controller.signal,
    clear: () => clearTimeout(timeoutId),
  }
}

export async function apiGet<T>(path: string): Promise<T> {
  const { signal, clear } = createTimeoutSignal()
  let response: Response
  try {
    response = await fetch(path, {
      method: "GET",
      credentials: "include",
      cache: "no-store",
      signal
    })
  } finally {
    clear()
  }
  const payload = await safeJson<T & { detail?: string; message?: string }>(response)
  if (!response.ok) {
    throw new Error(payload.detail ?? payload.message ?? "Request failed.")
  }
  return payload
}

export async function apiPost<T>(path: string, body: unknown): Promise<T> {
  const { signal, clear } = createTimeoutSignal()
  let response: Response
  try {
    response = await fetch(path, {
      method: "POST",
      credentials: "include",
      headers: {
        "Content-Type": "application/json"
      },
      body: JSON.stringify(body),
      signal
    })
  } finally {
    clear()
  }
  const payload = await safeJson<T & { detail?: string; message?: string }>(response)
  if (!response.ok) {
    throw new Error(payload.detail ?? payload.message ?? "Request failed.")
  }
  return payload
}

export async function apiPostForm<T>(path: string, body: FormData): Promise<T> {
  const { signal, clear } = createTimeoutSignal()
  let response: Response
  try {
    response = await fetch(path, {
      method: "POST",
      credentials: "include",
      body,
      signal
    })
  } finally {
    clear()
  }
  const payload = await safeJson<T & { detail?: string; message?: string }>(response)
  if (!response.ok) {
    throw new Error(payload.detail ?? payload.message ?? "Request failed.")
  }
  return payload
}
