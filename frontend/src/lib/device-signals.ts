export type DeviceSignals = {
  user_agent: string
  screen_width: number
  screen_height: number
  color_depth: number
  timezone: string
  language: string
  platform: string
  hardware_concurrency: number
  touch_support: boolean
  canvas_hash: string
  webgl_hash: string
  fonts_hash: string
}

function toHash(input: string) {
  let hash = 0
  for (let index = 0; index < input.length; index += 1) {
    hash = (hash << 5) - hash + input.charCodeAt(index)
    hash |= 0
  }
  return Math.abs(hash).toString(16)
}

function getCanvasHash() {
  const canvas = document.createElement("canvas")
  const context = canvas.getContext("2d")
  if (!context) {
    return ""
  }

  canvas.width = 220
  canvas.height = 48
  context.textBaseline = "top"
  context.font = "16px Georgia"
  context.fillStyle = "#14532d"
  context.fillRect(0, 0, 220, 48)
  context.fillStyle = "#f8f5ee"
  context.fillText("KYC fingerprint", 10, 12)

  return toHash(canvas.toDataURL())
}

function getWebGlHash() {
  const canvas = document.createElement("canvas")
  const gl = canvas.getContext("webgl") as WebGLRenderingContext | null

  if (!gl || typeof WebGLRenderingContext === "undefined") {
    return ""
  }

  const debugInfo = gl.getExtension("WEBGL_debug_renderer_info")
  const vendor = debugInfo
    ? gl.getParameter(debugInfo.UNMASKED_VENDOR_WEBGL)
    : "unknown"
  const renderer = debugInfo
    ? gl.getParameter(debugInfo.UNMASKED_RENDERER_WEBGL)
    : "unknown"

  return toHash(`${vendor}:${renderer}`)
}

function getFontsHash() {
  const fontProbe = [
    "Aptos",
    "Trebuchet MS",
    "Georgia",
    "Courier New",
    "Segoe UI"
  ]

  return toHash(fontProbe.join("|"))
}

export async function collectDeviceSignals(): Promise<DeviceSignals> {
  const navigatorWithUaData = navigator as Navigator & {
    userAgentData?: {
      platform?: string
    }
  }

  return {
    user_agent: navigator.userAgent,
    screen_width: window.screen.width,
    screen_height: window.screen.height,
    color_depth: window.screen.colorDepth,
    timezone: Intl.DateTimeFormat().resolvedOptions().timeZone ?? "unknown",
    language: navigator.language ?? "en-US",
    platform:
      navigatorWithUaData.userAgentData?.platform ??
      navigator.platform ??
      "unknown",
    hardware_concurrency: navigator.hardwareConcurrency ?? 0,
    touch_support: navigator.maxTouchPoints > 0,
    canvas_hash: getCanvasHash(),
    webgl_hash: getWebGlHash(),
    fonts_hash: getFontsHash()
  }
}
