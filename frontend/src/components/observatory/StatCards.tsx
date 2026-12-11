// The three pastel cards at the top of the observatory. Owner: Nisa (FS-07).
import { formatClock, formatTokens, type CallStats } from './observatoryStats'

interface Props { stats: CallStats; tokensUsed: number; budget: number; running: boolean }

export function StatCards({ stats, tokensUsed, budget, running }: Props) {
  const percent = budget > 0 ? Math.min(100, Math.round((100 * tokensUsed) / budget)) : 0
  const retries = stats.retried === 1 ? '1 retry included' : stats.retried > 1 ? `${stats.retried} retries included` : 'No retries'
  return (
    <div className="grid grid-cols-3 gap-4">
      <div className="flex flex-col gap-1 rounded-card bg-indigo-tint p-5">
        <span className="text-[14px] font-bold text-indigo-text">Agent calls</span>
        <span className="text-[34px] font-extrabold leading-tight">{stats.calls}</span>
        <span className="help">{retries}{stats.failed > 0 && ` · ${stats.failed} failed`}</span>
      </div>
      <div className="flex flex-col gap-1 rounded-card bg-pink-tint p-5">
        <span className="text-[14px] font-bold text-pink-text">Token budget</span>
        <span className="text-[34px] font-extrabold leading-tight">
          {formatTokens(tokensUsed)} <span className="text-[14px] font-bold text-ink-muted">of {formatTokens(budget)}</span>
        </span>
        <div className="mt-1 h-2 overflow-hidden rounded-full bg-white" role="progressbar" aria-valuenow={percent} aria-valuemin={0} aria-valuemax={100} aria-label="Token budget used">
          <div className="h-full rounded-full bg-gradient-to-r from-indigo to-pink" style={{ width: `${percent}%` }} />
        </div>
        <span className="help">{percent}% used{percent >= 80 && ' · close to the limit'}</span>
      </div>
      <div className="flex flex-col gap-1 rounded-card bg-mint-tint p-5">
        <span className="text-[14px] font-bold text-mint-text">{running ? 'Time so far' : 'Total time'}</span>
        <span className="text-[34px] font-extrabold leading-tight">{formatClock(stats.seconds)}</span>
        <span className="help">From the first call to the last</span>
      </div>
    </div>
  )
}
