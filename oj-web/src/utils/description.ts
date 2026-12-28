export const localImageTypes = ['image/png', 'image/jpeg', 'image/webp']
export const localImageMaxBytes = 500 * 1024

export function imageUrl(value: string) {
  try {
    const url = new URL(value.trim())
    if (url.protocol === 'https:' && !url.username && !url.password)
      return url.href
  } catch {
    return null
  }
  return null
}

function embeddedImageUrl(value: string) {
  const comma = value.indexOf(',')
  const header = value.slice(0, comma)
  if (!localImageTypes.some((type) => header === 'data:' + type + ';base64'))
    return null
  const data = value.slice(comma + 1)
  if (
    !data ||
    data.length > Math.ceil(localImageMaxBytes / 3) * 4 ||
    data.length % 4
  )
    return null
  const padding = data.endsWith('==') ? 2 : data.endsWith('=') ? 1 : 0
  return (data.length / 4) * 3 - padding <= localImageMaxBytes &&
    /^[A-Za-z0-9+/]+={0,2}$/.test(data)
    ? value
    : null
}

export function imageMarkdown(url: string, alt: string) {
  const escapedAlt = alt.trim().replace(/[\\[\]]/g, '\\$&')
  return `![${escapedAlt}](<${url}>)`
}

type Part = { text: string } | { src: string; alt: string }

export function descriptionParts(description: string): Part[] {
  const parts: Part[] = []
  const imageLine =
    /^!\[((?:\\.|[^\]\\\r\n])*)\]\((?:<([^<>\r\n]+)>|([^)\s]+))\)[ \t]*\r?(?:\n|$)/gm
  let start = 0
  for (const match of description.matchAll(imageLine)) {
    const address = match[2] ?? match[3] ?? ''
    const src = address.startsWith('data:')
      ? embeddedImageUrl(address)
      : imageUrl(address)
    if (!src) continue
    if (match.index > start)
      parts.push({ text: description.slice(start, match.index) })
    parts.push({ src, alt: (match[1] ?? '').replace(/\\([\\[\]])/g, '$1') })
    start = match.index + match[0].length
  }
  if (start < description.length) parts.push({ text: description.slice(start) })
  return parts
}
