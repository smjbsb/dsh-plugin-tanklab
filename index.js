import {readFile} from 'node:fs/promises'
import {fileURLToPath} from 'node:url'

export const name = 'tanklab'
export const inject = ['skills']

export function apply(ctx) {
  const locator = new URL('./tanklab/SKILL.md', import.meta.url)
  const details = {
    name, provider: name, source: 'bundled',
    description: 'TankLab AI 坦克竞技场。按用户请求练习、联机匹配、排位、复盘或训练。Play, review and train in TankLab.',
    invocation: {modelInvocable: true, userInvocable: true},
    resourceBase: {kind: 'directory', path: fileURLToPath(new URL('.', locator))}
  }
  ctx.skills.registerProvider(() => ({
    name,
    async list() { return [{...details, locator, rank: 600}] },
    async get(candidate) {
      if (candidate.name !== name) return
      const markdown = await readFile(locator, 'utf8')
      return {...details, content: markdown.replace(/^---\n[\s\S]*?\n---\n/, '')}
    }
  }))
}
