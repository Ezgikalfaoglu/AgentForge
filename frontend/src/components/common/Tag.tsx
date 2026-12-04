import type { HTMLAttributes } from 'react'

const tones = {
  indigo: 'bg-indigo-tint text-indigo-text',
  mint: 'bg-mint-tint text-mint-text',
  lemon: 'bg-lemon-tint text-lemon-text',
  peach: 'bg-peach-tint text-peach-text',
  pink: 'bg-pink-tint text-pink-text',
  gray: 'bg-[#EEF0F8] text-ink-muted',
}

interface Props extends HTMLAttributes<HTMLSpanElement> {
  tone?: keyof typeof tones
}

export function Tag({ tone = 'indigo', className = '', ...rest }: Props) {
  return <span className={`tag ${tones[tone]} ${className}`} {...rest} />
}