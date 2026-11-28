import type { Register, PromptDecoration } from 'claude-code'

// „superboris” se colorează literă cu literă în curcubeu, ca „ultrathink”, doar acolo unde va și activa
// metoda: cuvântul gol, scris de utilizator. O mențiune între ghilimele, backtick-uri sau paranteze, o cale,
// o formă cu sufix (superboris-ul, superboris_demo) sau un bloc de cod nu activează nimic, deci nu se colorează.
// Activarea (contextul pentru Claude) o face hook-ul UserPromptSubmit din settings.json, superboris_hook.py,
// cu același tipar; tests/test_hook.py verifică pe aceleași mesaje că cele două dau același răspuns.
const CULORI = ['#ff5f5f', '#ff9f43', '#ffd93d', '#6bcb77', '#4d96ff', '#9b5de5', '#f15bb5']
const TIPAR = "(?<![A-Za-z0-9_/.~\\-`'\"„“”‘’«(\\[\\\\{‹])superboris(?![A-Za-z0-9_\\-`'\"“”’»)\\]}›]|[./\\\\][A-Za-z0-9_])"
const COD = /```[\s\S]*?```|`[^`\n]*`/g

// Pozițiile [început, sfârșit) ale cuvântului magic care activează metoda.
export function potriviri(text: string): [number, number][] {
        const curat = text.replace(COD, (m) => ' '.repeat(m.length))
        const gasite: [number, number][] = []
        for (const m of curat.matchAll(new RegExp(TIPAR, 'gi'))) {
                const s = m.index ?? 0
                gasite.push([s, s + m[0].length])
        }
        return gasite
}

function curcubeu(text: string): PromptDecoration[] {
        const d: PromptDecoration[] = []
        for (const [s, e] of potriviri(text)) {
                for (let i = s; i < e; i++) {
                        d.push({ start: i, end: i + 1, color: CULORI[(i - s) % CULORI.length], bold: true })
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

        // anunțul apare doar la mesajele scrise de om (nu la notificări de sarcini, declanșări programate etc.);
        // dacă ceva de aici dă greș, mesajul trece mai departe neschimbat
        on('prompt.submit', async ($, e, next) => {
                const om = e.origin.kind === 'composer' || e.origin.kind === 'bridge'
                if (om && potriviri(e.text).length) {
                        $.ui.toast('SUPERBORIS: orchestrare activată (analiză → plan → graf de agenți în herdr)')
                }
                return next(e)
        }).catch(($, e, next) => next(e))
}
