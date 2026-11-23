import type { Register, PromptDecoration } from 'claude-code'

// „superboris” se colorează literă cu literă în curcubeu, ca „ultrathink”.
// Activarea metodologiei (contextul pentru Claude) o face hook-ul UserPromptSubmit din settings.json.
const CULORI = ['#ff5f5f', '#ff9f43', '#ffd93d', '#6bcb77', '#4d96ff', '#9b5de5', '#f15bb5']

function curcubeu(text: string): PromptDecoration[] {
        const d: PromptDecoration[] = []
        for (const m of text.matchAll(/superboris/gi)) {
                const s = m.index ?? 0
                for (let i = 0; i < m[0].length; i++) {
                        d.push({ start: s + i, end: s + i + 1, color: CULORI[i % CULORI.length], bold: true })
                }
        }
        return d
}

export const register: Register = (on) => {
        // tastare și lipire: decorațiile vin în răspunsul editării
        on('prompt.edit', async ($, e, next) => {
                const r = await next(e)
                const d = curcubeu(r.text)
                return d.length ? { ...r, decorations: [...(r.decorations ?? []), ...d] } : r
        })

        // istoric, undo, completări: se pictează peste textul nou
        on('prompt.change', async ($, e, next) => {
                const r = await next(e)
                const d = curcubeu(e.text)
                if (d.length) void $.prompt.paint({ text: e.text, decorations: d })
                return r
        })

        on('prompt.submit', async ($, e, next) => {
                if (/superboris/i.test(e.text)) $.ui.toast('SUPERBORIS: orchestrare dinamică activată (Meta-Agent + graf de agenți în herdr)')
                return next(e)
        })
}
