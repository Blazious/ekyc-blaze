(function (global) {
  "use strict";

  async function sha256Hex(value) {
    const input = new TextEncoder().encode(String(value || ""));
    if (!global.crypto || !global.crypto.subtle) {
      let hash = 0;
      for (let index = 0; index < input.length; index += 1) {
        hash = (hash << 5) - hash + input[index];
        hash |= 0;
      }
      return Math.abs(hash).toString(16);
    }

    const digest = await crypto.subtle.digest("SHA-256", input);
    return Array.from(new Uint8Array(digest))
      .map(function (byte) {
        return byte.toString(16).padStart(2, "0");
      })
      .join("");
  }

  async function getCanvasHash() {
    try {
      const canvas = document.createElement("canvas");
      canvas.width = 280;
      canvas.height = 80;
      const ctx = canvas.getContext("2d");
      if (!ctx) {
        return "";
      }

      ctx.textBaseline = "top";
      ctx.font = "16px 'Arial'";
      ctx.fillStyle = "#f60";
      ctx.fillRect(10, 10, 120, 32);
      ctx.fillStyle = "#069";
      ctx.fillText("KYC Fingerprint", 14, 16);
      ctx.strokeStyle = "rgba(120, 40, 180, 0.8)";
      ctx.arc(210, 35, 18, 0, Math.PI * 1.5);
      ctx.stroke();

      return sha256Hex(canvas.toDataURL());
    } catch (error) {
      console.warn("Canvas fingerprinting failed.", error);
      return "";
    }
  }

  async function getWebglHash() {
    try {
      const canvas = document.createElement("canvas");
      const gl =
        canvas.getContext("webgl") ||
        canvas.getContext("experimental-webgl");

      if (!gl) {
        return "";
      }

      const debugInfo = gl.getExtension("WEBGL_debug_renderer_info");
      const renderer = debugInfo
        ? gl.getParameter(debugInfo.UNMASKED_RENDERER_WEBGL)
        : gl.getParameter(gl.RENDERER);
      const vendor = debugInfo
        ? gl.getParameter(debugInfo.UNMASKED_VENDOR_WEBGL)
        : gl.getParameter(gl.VENDOR);

      return sha256Hex([vendor, renderer].join("|"));
    } catch (error) {
      console.warn("WebGL fingerprinting failed.", error);
      return "";
    }
  }

  async function getFontsHash() {
    try {
      const fonts = [
        "Arial",
        "Calibri",
        "Cambria",
        "Courier New",
        "Georgia",
        "Helvetica",
        "Roboto",
        "Tahoma",
        "Times New Roman",
        "Trebuchet MS",
        "Verdana"
      ];
      const baseFonts = ["monospace", "sans-serif", "serif"];
      const testString = "mmmmmmmmmmlli";
      const testSize = "72px";
      if (!document.body) {
        return "";
      }

      const container = document.createElement("div");

      container.style.position = "absolute";
      container.style.left = "-9999px";
      container.style.visibility = "hidden";
      document.body.appendChild(container);

      const baseline = {};
      baseFonts.forEach(function (baseFont) {
        const span = document.createElement("span");
        span.style.fontFamily = baseFont;
        span.style.fontSize = testSize;
        span.textContent = testString;
        container.appendChild(span);
        baseline[baseFont] = {
          width: span.offsetWidth,
          height: span.offsetHeight
        };
      });

      const detected = [];
      fonts.forEach(function (font) {
        const matched = baseFonts.some(function (baseFont) {
          const span = document.createElement("span");
          span.style.fontFamily = "'" + font + "'," + baseFont;
          span.style.fontSize = testSize;
          span.textContent = testString;
          container.appendChild(span);

          const differs =
            span.offsetWidth !== baseline[baseFont].width ||
            span.offsetHeight !== baseline[baseFont].height;

          container.removeChild(span);
          return differs;
        });

        if (matched) {
          detected.push(font);
        }
      });

      document.body.removeChild(container);
      return sha256Hex(detected.sort().join("|"));
    } catch (error) {
      console.warn("Font fingerprinting failed.", error);
      return "";
    }
  }

  async function collectSignals() {
    const screenWidth = global.screen && global.screen.width ? global.screen.width : 0;
    const screenHeight = global.screen && global.screen.height ? global.screen.height : 0;
    const colorDepth = global.screen && global.screen.colorDepth ? global.screen.colorDepth : 0;
    const timezone =
      global.Intl && Intl.DateTimeFormat
        ? Intl.DateTimeFormat().resolvedOptions().timeZone || ""
        : "";

    const canvasHash = await getCanvasHash();
    const webglHash = await getWebglHash();
    const fontsHash = await getFontsHash();

    return {
      user_agent: global.navigator.userAgent || "",
      screen_width: screenWidth,
      screen_height: screenHeight,
      color_depth: colorDepth,
      timezone: timezone,
      language: global.navigator.language || "",
      platform:
        global.navigator.platform ||
        (global.navigator.userAgentData && global.navigator.userAgentData.platform) ||
        "",
      hardware_concurrency: global.navigator.hardwareConcurrency || 0,
      touch_support:
        Boolean("ontouchstart" in global) ||
        (global.navigator.maxTouchPoints || 0) > 0,
      canvas_hash: canvasHash,
      webgl_hash: webglHash,
      fonts_hash: fontsHash
    };
  }

  async function postFingerprint(config, signals) {
    const apiUrl = String(config.api_url || "").replace(/\/$/, "");
    if (!apiUrl) {
      throw new Error("api_url is required.");
    }

    const response = await fetch(apiUrl + "/device/fingerprint", {
      method: "POST",
      headers: {
        "Content-Type": "application/json"
      },
      body: JSON.stringify({
        user_id: config.user_id,
        kyc_job_id: config.kyc_job_id,
        signals: signals
      })
    });

    const text = await response.text();
    let payload = null;

    try {
      payload = text ? JSON.parse(text) : null;
    } catch (error) {
      payload = { error: text || "Invalid JSON response." };
    }

    if (!response.ok) {
      throw new Error(payload && payload.detail ? payload.detail : payload.error || "Fingerprint request failed.");
    }

    return payload;
  }

  async function collect(config) {
    if (!config || !config.user_id || !config.kyc_job_id || !config.api_url) {
      throw new Error("user_id, kyc_job_id, and api_url are required.");
    }

    const signals = await collectSignals();
    const result = await postFingerprint(config, signals);
    global.DeviceFingerprint.lastSignals = signals;
    global.DeviceFingerprint.lastResult = result;
    return result;
  }

  global.DeviceFingerprint = {
    collect: collect,
    lastSignals: null,
    lastResult: null
  };
})(window);
