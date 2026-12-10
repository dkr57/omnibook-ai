import type { Config } from "tailwindcss";

const config: Config = {
  content: [
    "./src/pages/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/components/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/app/**/*.{js,ts,jsx,tsx,mdx}",
  ],
  theme: {
    extend: {
      colors: {
        ink: {
          DEFAULT: "#16232e",
          soft: "#2a3a48",
          muted: "#5c6b78",
        },
        paper: {
          DEFAULT: "#eef1f0",
          deep: "#e2e7e5",
          raised: "#f7f8f7",
          line: "#cfd6d3",
        },
        moss: {
          DEFAULT: "#3a5a40",
          deep: "#274032",
          mist: "#d7e4d9",
        },
        lexile: {
          target: "#5b8fa8",
          out: "#c4a35a",
        },
      },
      fontFamily: {
        display: [
          "Iowan Old Style",
          "Palatino Linotype",
          "Palatino",
          "Book Antiqua",
          "Georgia",
          "serif",
        ],
        sans: ["var(--font-sans)", "ui-sans-serif", "system-ui", "sans-serif"],
        reading: [
          "Iowan Old Style",
          "Palatino Linotype",
          "Palatino",
          "Book Antiqua",
          "Georgia",
          "serif",
        ],
        mono: ["var(--font-mono)", "ui-monospace", "monospace"],
      },
      boxShadow: {
        page: "0 12px 40px -18px rgba(22, 35, 46, 0.35)",
        card: "0 2px 0 rgba(22, 35, 46, 0.04), 0 18px 36px -24px rgba(22, 35, 46, 0.4)",
      },
      backgroundImage: {
        "paper-grain":
          "radial-gradient(ellipse at 20% 0%, rgba(58, 90, 64, 0.06), transparent 45%), radial-gradient(ellipse at 90% 20%, rgba(91, 143, 168, 0.07), transparent 40%), linear-gradient(180deg, #eef1f0 0%, #e2e7e5 100%)",
      },
    },
  },
  plugins: [],
};
export default config;
