export function Logo({ size = 36 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 40 40" aria-hidden="true">
      <defs><linearGradient id="af-logo" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stopColor="#5B5BFF" /><stop offset="1" stopColor="#FF5C9A" /></linearGradient></defs>
      <rect width="40" height="40" rx="12" fill="url(#af-logo)" />
      <g fill="none" stroke="#fff" strokeWidth="2.6" strokeLinecap="round"><path d="M20 31 V18" /><path d="M20 20 C20 14 15 12.5 11.5 12.5" /><path d="M20 23 C20 17 25 15.5 28.5 15.5" /></g>
      <circle cx="11" cy="12.5" r="3.4" fill="#FFD23F" /><circle cx="29" cy="15.5" r="3.4" fill="#2DD4A4" /><circle cx="20" cy="31" r="2.6" fill="#fff" />
    </svg>
  )
}
