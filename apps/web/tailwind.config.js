/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        surface: "#f8fafc",
        ink: "#0f172a",
        accent: "#0284c7",
        ok: "#15803d",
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
