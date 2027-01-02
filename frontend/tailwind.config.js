/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html','./src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      colors: {
        paper: '#FBF7EF',
        ivory: '#F4EDE4',
        card: '#FFFFFF',
        card2: '#F4EDE4',
        line: '#E3D8C8',
        ink: '#33252B',
        muted: '#5B4A3F',
        wine: { DEFAULT: '#68263B', dark: '#521D30', soft: '#7A3349' },
        saffron: '#F8E4B1',
        clay: '#F8DED3',
        claydeep: '#9A3412'
      }
    }
  },
  plugins: []
}
