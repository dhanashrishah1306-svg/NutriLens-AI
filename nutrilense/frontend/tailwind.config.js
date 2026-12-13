/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        forest: { 50: "#eef4f0", 100: "#d6e5dc", 200: "#addbc0", 300: "#7fb596", 500: "#2f6b4f", 600: "#245640", 700: "#1d4533", 800: "#163527", 900: "#0f2419" },
        paper: "#f4f6f1",
        ink: "#14201b",
        signal: { green: "#2e7d4f", amber: "#d99a00", red: "#c0392b" },
      },
      fontFamily: {
        display: ['"Iowan Old Style"', '"Palatino Linotype"', "Palatino", "Georgia", "serif"],
        body: ["Inter", "system-ui", '"Segoe UI"', "Roboto", "sans-serif"],
      },
    },
  },
  plugins: [],
};
