import type { Config } from "tailwindcss"

const config: Config = {
  content: ["./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        ink: "#111827",
        paper: "#f8f5ee",
        sand: "#eadfce",
        ember: "#b45309",
        pine: "#14532d",
        sea: "#0f766e",
        mist: "#dbe4df"
      },
      boxShadow: {
        float: "0 24px 64px rgba(17, 24, 39, 0.14)"
      },
      borderRadius: {
        "4xl": "2rem"
      }
    }
  },
  plugins: []
}

export default config
