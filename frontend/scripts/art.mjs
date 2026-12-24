// Las ilustraciones de Mango no están en el repositorio. Antes de compilar, cada una que
// falte se descarga de MANGO_ART_URL; sin esa variable se usa un dibujo de reemplazo.
import { copyFile, mkdir, stat, writeFile } from 'node:fs/promises'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'

const root = join(dirname(fileURLToPath(import.meta.url)), '..')
const FOLDERS = {
  'src/shared/assets/mango/sprites': ['alert', 'idle', 'success', 'thinking', 'walk'].map(
    (state) => `${state}.webp`,
  ),
  public: ['apple-touch-icon', 'icon-192', 'icon-512', 'icon-64', 'icon-maskable-512'].map(
    (icon) => `${icon}.png`,
  ),
}
const source = process.env.MANGO_ART_URL?.replace(/\/$/, '')

for (const [folder, files] of Object.entries(FOLDERS)) {
  await mkdir(join(root, folder), { recursive: true })
  for (const file of files) {
    const target = join(root, folder, file)
    if (await stat(target).catch(() => null)) continue
    if (!source) {
      await copyFile(join(root, 'art-placeholders', file), target)
      continue
    }
    const response = await fetch(`${source}/${file}`)
    // Mejor que falle la publicación a que salga sin Mango
    if (!response.ok) throw new Error(`No pude descargar ${file}: ${response.status}`)
    await writeFile(target, Buffer.from(await response.arrayBuffer()))
  }
}
