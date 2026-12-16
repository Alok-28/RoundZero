import type { HTMLAttributes, ReactNode } from 'react'
import SpotlightCard from './reactbits/SpotlightCard/SpotlightCard'
import { useResolvedTheme } from '../hooks/useResolvedTheme'

/** React Bits SpotlightCard tuned to DryRun: olive glow on light, tan glow on dark. */
export default function Spot({ children, className = '', ...rest }: HTMLAttributes<HTMLDivElement> & { children: ReactNode }) {
  const theme = useResolvedTheme()
  return <SpotlightCard {...rest} className={`spot ${className}`} theme={theme}
    spotlightColor={theme === 'dark' ? '#dda15e' : '#606c38'} intensity={theme === 'dark' ? 0.35 : 0.22} spotlightSize={340}>
    {children}
  </SpotlightCard>
}
