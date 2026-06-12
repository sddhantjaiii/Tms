import type { Config } from "tailwindcss";

const config: Config = {
  content: ["./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        ink: "#16181d",
        paper: "#f7f7f4",
        line: "#e7e6e1",
        brand: {
          50: "#eef2ff",
          100: "#e0e7ff",
          500: "#6366f1",
          600: "#4f46e5",
          700: "#4338ca",
        },
      },
      fontFamily: {
        sans: ["var(--font-sans)", "system-ui", "sans-serif"],
      },
      boxShadow: {
        card: "0 1px 2px rgba(22,24,29,0.04), 0 1px 6px rgba(22,24,29,0.04)",
        pop: "0 4px 24px rgba(22,24,29,0.12)",
      },
    },
  },
  plugins: [],
};

export default config;
