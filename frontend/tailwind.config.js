/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      colors: {
        // Deliberately restrained, government-form palette: a single ink blue
        // for chrome and actions, with red and green reserved exclusively for
        // "you owe" and "you are owed" so those never compete for attention.
        //
        // The ramp was widened from seven steps to eleven because the original
        // had no value between 300 and 500, which forced borders, dividers and
        // muted text onto the same three tones and left every surface looking
        // equally flat.
        ink: {
          50: "#F6F8FB",
          100: "#EDF1F7",
          200: "#DCE3EE",
          300: "#BFCADD",
          400: "#93A2BC",
          500: "#6B7C9B",
          600: "#4C5F80",
          700: "#2C3E5C",
          800: "#1F2E47",
          900: "#16233A",
          950: "#0C1526",
        },
        // One accent, used only for moments the taxpayer should notice: the
        // recommended regime, a saving they have not claimed, an active step.
        accent: {
          50: "#ECFBF6",
          100: "#D2F5E9",
          200: "#A7EAD4",
          400: "#3FC79B",
          500: "#1FAE84",
          600: "#12906C",
          700: "#0E7256",
        },
        payable: {
          bg: "#FDEDED",
          border: "#F5C2C0",
          text: "#A6231C",
        },
        refund: {
          bg: "#EAF6EE",
          border: "#B7DEC5",
          text: "#1B6B3A",
        },
      },
      fontFamily: {
        sans: ["Inter", "Segoe UI", "system-ui", "sans-serif"],
      },
      fontSize: {
        // A display size for the one number on each screen that matters most.
        display: ["2.5rem", { lineHeight: "1.1", letterSpacing: "-0.02em" }],
      },
      boxShadow: {
        // Elevation is what separated this from looking like a prototype:
        // flat white boxes on a flat background read as unstyled markup.
        card: "0 1px 2px rgba(22, 35, 58, 0.04), 0 1px 3px rgba(22, 35, 58, 0.06)",
        lift: "0 4px 12px rgba(22, 35, 58, 0.07), 0 1px 3px rgba(22, 35, 58, 0.05)",
        hero: "0 12px 32px rgba(22, 35, 58, 0.10), 0 2px 8px rgba(22, 35, 58, 0.06)",
      },
      backgroundImage: {
        "ink-gradient": "linear-gradient(135deg, #1F2E47 0%, #2C3E5C 55%, #345070 100%)",
      },
      keyframes: {
        "fade-up": {
          from: { opacity: "0", transform: "translateY(6px)" },
          to: { opacity: "1", transform: "translateY(0)" },
        },
      },
      animation: {
        "fade-up": "fade-up 240ms ease-out both",
      },
    },
  },
  plugins: [],
};
