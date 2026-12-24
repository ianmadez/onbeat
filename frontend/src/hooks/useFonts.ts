import { useCallback, useEffect, useState } from 'react'

import {
  apiBase,
  errorText,
  installFont,
  listFonts,
  uploadFont,
  type InstalledFont,
} from '../services/api'

/** Families already registered with the browser (shared across hook users). */
const registered = new Set<string>()

/**
 * Register a backend font file with the browser so previews draw with the
 * exact file libass will use at export time.
 */
export async function register(font: InstalledFont): Promise<void> {
  const key = `${font.family}|${font.url}`
  if (registered.has(key)) return
  registered.add(key)
  try {
    const face = new FontFace(font.family, `url("${apiBase()}${font.url}")`)
    document.fonts.add(await face.load())
  } catch {
    registered.delete(key) // missing or broken file: the browser falls back
  }
}

export function useFonts() {
  const [fonts, setFonts] = useState<InstalledFont[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  const refresh = useCallback(async () => {
    try {
      const list = await listFonts()
      setFonts(list)
      setError(null)
      await Promise.all(list.map(register))
    } catch (err) {
      setError(errorText(err))
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    let live = true
    listFonts()
      .then(async (list) => {
        if (!live) return
        setFonts(list)
        await Promise.all(list.map(register))
      })
      .catch((err: unknown) => live && setError(errorText(err)))
      .finally(() => live && setLoading(false))
    return () => {
      live = false
    }
  }, [])

  const install = useCallback(
    async (id: string): Promise<InstalledFont> => {
      const font = await installFont(id)
      await register(font)
      await refresh()
      return font
    },
    [refresh],
  )

  const upload = useCallback(
    async (file: File): Promise<InstalledFont> => {
      const font = await uploadFont(file)
      await register(font)
      await refresh()
      return font
    },
    [refresh],
  )

  return { fonts, loading, error, refresh, install, upload }
}
