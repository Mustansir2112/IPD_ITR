/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      colors: {
        // Deliberately restrained, government-form palette: a single ink blue
        // for chrome and actions, with red and green reserved exclusively for
        // "you owe" and "you are owed" so those never compete for attention.
        ink: {
          50: "#F4F6FA",
          100: "#E8ECF3",
          200: "#CBD4E3",
          300: "#A3B1C8",
          500: "#5A6C8C",
          700: "#2C3E5C",
          900: "#16233A",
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
    },
  },
  plugins: [],
};
