// A dark code panel with a stored input or output as indented JSON. Owner: Nisa (FS-07).
export function JsonViewer({ title, value }: { title: string; value: Record<string, unknown> | null | undefined }) {
  return (
    <div className="flex min-w-0 flex-col gap-3 rounded-card bg-ink p-5 text-white">
      <h3 className="text-[13px] font-extrabold uppercase tracking-wide text-white/80">{title}</h3>
      {value
        ? <pre className="max-h-96 overflow-auto font-mono text-[12.5px] leading-relaxed text-[#C9CEFF]">{JSON.stringify(value, null, 2)}</pre>
        : <p className="text-[13px] text-white/60">Nothing stored for this call.</p>}
    </div>
  )
}
