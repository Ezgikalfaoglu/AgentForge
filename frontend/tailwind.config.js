/** Research Canopy · Pastel-Pop tokens. Keep in sync with src/styles/tokens.css and docs/design/design-system.md */
export default {
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      fontFamily: { sans: ['"Plus Jakarta Sans"', 'system-ui', 'sans-serif'], mono: ['"JetBrains Mono"', 'monospace'] },
      colors: {
        ink: { DEFAULT: '#1B1E3C', muted: '#5F6488', soft: '#9AA0BF' },
        mist: '#F4F6FF', line: '#E1E4F3',
        indigo: { DEFAULT: '#5B5BFF', text: '#3C3CE0', tint: '#ECECFF' },
        mint: { DEFAULT: '#2DD4A4', text: '#0B7A5B', tint: '#DDF8EF' },
        lemon: { DEFAULT: '#FFD23F', text: '#8A6A00', tint: '#FFF6D6' },
        peach: { DEFAULT: '#FF8A5B', text: '#C2501F', tint: '#FFEDE4' },
        pink: { DEFAULT: '#FF5C9A', text: '#D12A68', tint: '#FFE4EF' },
      },
      borderRadius: { card: '24px', btn: '14px' },
      boxShadow: { card: '0 1px 2px rgba(27,30,60,.05), 0 12px 32px -14px rgba(27,30,60,.14)' },
    },
  },
  plugins: [],
}
