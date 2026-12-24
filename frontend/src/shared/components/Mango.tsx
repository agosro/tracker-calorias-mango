import alert from '../assets/mango/sprites/alert.webp'
import idle from '../assets/mango/sprites/idle.webp'
import success from '../assets/mango/sprites/success.webp'
import thinking from '../assets/mango/sprites/thinking.webp'
import walk from '../assets/mango/sprites/walk.webp'

// Cada imagen es una tira de 4 cuadros. La duración es la de una vuelta completa
const STATES = {
  idle: { sprite: idle, speed: '[animation-duration:2.4s]' },
  thinking: { sprite: thinking, speed: '[animation-duration:1.6s]' },
  success: { sprite: success, speed: '[animation-duration:1.2s]' },
  alert: { sprite: alert, speed: '[animation-duration:2s]' },
  walk: { sprite: walk, speed: '[animation-duration:0.8s]' },
}

export type MangoState = keyof typeof STATES

interface Props {
  state: MangoState
  animated: boolean
  large?: boolean
}

export function Mango({ state, animated, large }: Props) {
  const { sprite, speed } = STATES[state]
  return (
    <span
      className={`${large ? 'size-23' : 'size-16'} flex-none bg-[length:400%_100%] ${
        animated ? `motion-safe:animate-sprite ${speed}` : ''
      }`}
      style={{ backgroundImage: `url(${sprite})` }}
      aria-hidden="true"
    />
  )
}
