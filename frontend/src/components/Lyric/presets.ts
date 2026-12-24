import type { LyricPreset } from '../../types/timeline'

export type Palette = [text: string, highlight: string, outline: string]

/** The five lyric styles (backend: services/compiler/lyric_presets.py). */
export const PRESETS: { id: LyricPreset; name: string; blurb: string }[] = [
  { id: 'accent-build', name: 'Accent build', blurb: 'Line builds up top, the sung word glows gold.' },
  { id: 'hero-word', name: 'Hero word', blurb: 'Held words take the whole screen. Tilted, loud.' },
  { id: 'echo-stack', name: 'Echo stack', blurb: 'Held words echo up the frame in two colours.' },
  { id: 'confetti-type', name: 'Confetti type', blurb: 'Every word its own pastel. Playful, busy.' },
  { id: 'grain-stamp', name: 'Grain stamp', blurb: 'Small caps stamped on, big on the stressed word.' },
]

/** Ready colour sets for each look: text, highlight, outline ('' = the look's own). */
export const PALETTES: Record<LyricPreset, { name: string; colors: Palette }[]> = {
  'accent-build': [
    { name: 'Red alert', colors: ['#FFFFFF', '#FF3B3B', '#000000'] },
    { name: 'Ice', colors: ['#EAF6FF', '#38C6FF', '#06121F'] },
    { name: 'Mint', colors: ['#FFFFFF', '#3DF5A6', '#00140C'] },
    { name: 'Ink on cream', colors: ['#17130F', '#C2410C', '#FFF4DC'] },
  ],
  'hero-word': [
    { name: 'Blood orange', colors: ['#FF5A1F', '#FFE8D6', ''] },
    { name: 'White heat', colors: ['#FFFFFF', '#FF2D55', ''] },
    { name: 'Electric', colors: ['#38E1FF', '#FF4FD8', ''] },
    { name: 'Gold chain', colors: ['#FFC83D', '#FFFFFF', '#1A1200'] },
  ],
  'echo-stack': [
    { name: 'Sunset', colors: ['#FFB03A', '#FF3D7F', ''] },
    { name: 'Deep sea', colors: ['#7CF5E6', '#3D7BFF', ''] },
    { name: 'Mono', colors: ['#FFFFFF', '#9CA3AF', ''] },
    { name: 'Candy', colors: ['#FF9BD2', '#FFF06A', ''] },
  ],
  'confetti-type': [
    { name: 'Black and yellow', colors: ['#FFE500', '#FFFFFF', '#000000'] },
    { name: 'Berry', colors: ['#FF7AB6', '#C7A6FF', '#22062A'] },
    { name: 'Sea glass', colors: ['#9FF5D0', '#8FD3FF', '#04222B'] },
    { name: 'Peach', colors: ['#FFC9A3', '#FFFFFF', '#3A1206'] },
  ],
  'grain-stamp': [
    { name: 'Rust', colors: ['#F4EFE6', '#E4572E', ''] },
    { name: 'Acid', colors: ['#FFFFFF', '#D7FF3E', ''] },
    { name: 'Bone on black', colors: ['#F4EFE6', '#F4EFE6', '#000000'] },
    { name: 'Midnight', colors: ['#DDE7FF', '#7AA2FF', '#050A1C'] },
  ],
}
