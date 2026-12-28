import MarkdownIt from 'markdown-it'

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

const markdown = new MarkdownIt({ html: false, breaks: true })

markdown.renderer.rules.image = (tokens, index, options, env, renderer) => {
  const token = tokens[index]
  const address = String(token.attrGet('src') ?? '')
  const src = address.startsWith('data:')
    ? embeddedImageUrl(address)
    : imageUrl(address)
  const alt = renderer.renderInlineAsText(token.children ?? [], options, env)
  if (!src) return markdown.utils.escapeHtml(alt)

  token.attrSet('src', src)
  token.attrSet('alt', alt)
  token.attrSet('loading', 'lazy')
  token.attrSet('referrerpolicy', 'no-referrer')
  return renderer.renderToken(tokens, index, options)
}

export function renderDescription(description: string) {
  return markdown.render(description)
}
