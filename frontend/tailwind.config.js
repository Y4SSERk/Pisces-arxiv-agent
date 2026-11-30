/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        pisces: {
          bg: '#0a1118',
          surface: '#111b24',
          border: '#1e2d3d',
          accent: '#00e5c8',
          text: '#ffffff',
          muted: '#8ba3b8',
          dark: '#0a1118',
          pending: '#2a3d50',
        },
      },
      fontFamily: {
        sans: ['Inter', 'ui-sans-serif', 'system-ui', 'sans-serif'],
        mono: ['JetBrains Mono', 'ui-monospace', 'monospace'],
      },
      maxWidth: {
        pisces: '1100px',
      },
    },
  },
  plugins: [],
}
