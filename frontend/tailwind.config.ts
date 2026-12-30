import type { Config } from "tailwindcss";

export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        graphite: {
          DEFAULT: "#17242B",
          surface: "#20323A",
        },
        teal: {
          brand: "#0E9F8A",
          dark: "#08796C",
        },
        amber: {
          accent: "#F2B544",
        },
        canvas: "#F5F7F5",
        ink: {
          primary: "#17242B",
          secondary: "#627179",
        },
      },
      fontFamily: {
        sans: ["Inter", "system-ui", "sans-serif"],
        mono: ["JetBrains Mono", "ui-monospace", "monospace"],
      },
    },
  },
  plugins: [],
} satisfies Config;
