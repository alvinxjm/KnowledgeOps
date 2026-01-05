/** @type {import('tailwindcss').Config} */
module.exports = {
  content: [
    './src/pages/**/*.{js,ts,jsx,tsx,mdx}',
    './src/components/**/*.{js,ts,jsx,tsx,mdx}',
    './src/app/**/*.{js,ts,jsx,tsx,mdx}',
  ],
  theme: {
    extend: {
      colors: {
        primary: {
          50: '#eff6ff',
          500: '#3b82f6',
          600: '#2563eb',
          700: '#1d4ed8',
        },
        text: {
          primary: 'rgb(31, 41, 55)',
          secondary: 'rgb(107, 114, 128)',
          placeholder: 'rgb(156, 163, 175)',
        },
        background: {
          primary: 'rgb(255, 255, 255)',
          secondary: 'rgb(249, 250, 251)',
          input: 'rgb(255, 255, 255)',
        }
      },
    },
  },
  darkMode: 'media',
  plugins: [],
};