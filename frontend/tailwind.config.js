/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      colors: {
        uvic: { blue: "#003F87", yellow: "#F5A623" },
      },
    },
  },
  plugins: [],
}

