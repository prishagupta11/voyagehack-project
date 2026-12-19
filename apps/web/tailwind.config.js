import { TOKENS } from "./src/tokens";

/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: TOKENS.colors,
      fontFamily: TOKENS.fontFamily,
      spacing: TOKENS.spacing,
      borderRadius: TOKENS.borderRadius,
    },
  },
  plugins: [],
};
