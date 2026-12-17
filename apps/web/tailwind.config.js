/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        surface: "#f8fafc",
        panel: "#ffffff",
        ink: "#0f172a",
        muted: "#475569",
        border: "#e2e8f0",
        accent: "#0284c7",
        ok: "#15803d",
        warn: "#b45309",
        err: "#b91c1c",
      },
      spacing: {
        page: "2rem",
        card: "1.5rem",
        gap: "1rem",
      },
    },
  },
  plugins: [],
};
