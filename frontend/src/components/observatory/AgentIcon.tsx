// The coloured square with the agent's icon. Owner: Nisa (FS-07).
import { agentLook } from './agentLook'

const sizes = { sm: { box: 'h-9 w-9 rounded-xl', icon: 18 }, lg: { box: 'h-12 w-12 rounded-2xl', icon: 24 } } as const

export function AgentIcon({ agent, size = 'sm' }: { agent: string; size?: keyof typeof sizes }) {
  const { icon: Icon, tile } = agentLook(agent)
  const s = sizes[size]
  return (
    <span className={`flex shrink-0 items-center justify-center ${s.box} ${tile}`}>
      <Icon size={s.icon} strokeWidth={2.4} aria-hidden />
    </span>
  )
}
