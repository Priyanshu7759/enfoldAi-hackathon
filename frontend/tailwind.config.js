/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,jsx,ts,tsx}'],
  theme: {
    extend: {
      colors: {
        slatebg: '#0b1120',
        surface: '#111827',
        panel: '#162033',
      },
    },
  },
  plugins: [],
};
