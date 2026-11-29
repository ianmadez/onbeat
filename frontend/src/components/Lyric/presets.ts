import type { LyricPreset } from '../../types/timeline'

/** The five lyric styles (backend: services/compiler/lyric_presets.py). */
export const PRESETS: { id: LyricPreset; name: string; blurb: string }[] = [
  { id: 'accent-build', name: 'Accent build', blurb: 'Line builds up top, the sung word glows gold.' },
  { id: 'hero-word', name: 'Hero word', blurb: 'Held words take the whole screen. Tilted, loud.' },
  { id: 'echo-stack', name: 'Echo stack', blurb: 'Held words echo up the frame in two colours.' },
  { id: 'confetti-type', name: 'Confetti type', blurb: 'Every word its own pastel. Playful, busy.' },
  { id: 'grain-stamp', name: 'Grain stamp', blurb: 'Small caps stamped on, big on the stressed word.' },
]
