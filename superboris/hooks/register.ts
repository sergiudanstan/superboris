import type { Register, PromptDecoration } from 'claude-code'

// „superboris” se colorează literă cu literă în curcubeu, ca „ultrathink”, doar acolo unde va și activa
// metoda: cuvântul gol, scris de utilizator. O mențiune între ghilimele, backtick-uri sau paranteze, o cale,
// o formă cu sufix (superboris-ul, superboris_demo) sau un bloc de cod nu activează nimic, deci nu se colorează.
// Activarea (contextul pentru Claude) o face hook-ul UserPromptSubmit din settings.json, superboris_hook.py,
// cu același tipar; tests/test_hook.py verifică pe aceleași mesaje că cele două dau același răspuns.
const CULORI = ['#ff5f5f', '#ff9f43', '#ffd93d', '#6bcb77', '#4d96ff', '#9b5de5', '#f15bb5']
const TIPAR = "(?<![A-Za-z0-9_/.~\\-`'\"„“”‘’«(\\[\\\\{‹])superboris(?![A-Za-z0-9_\\-`'\"“”’»)\\]}›]|[./\\\\][A-Za-z0-9_])"
const COD = /```[\s\S]*?```|`[^`\n]*`/g
// aceeași ordine ca superboris_hook.curata; local-command- înainte de command-, altfel familia scurtă înghite numele lung
const DESCHIDERE = /<(task-notification|agent-message|cross-session-message|system-reminder|pasted_content|local-command-[a-z-]+|command-[a-z-]+)/gi
const FAMILIE = /^(?:local-command-|command-)/i

function granita(a: string, b: string | undefined): boolean {
        const cuvant = (c: string | undefined) => c !== undefined && /[A-Za-z0-9_]/.test(c)
        return cuvant(a) !== cuvant(b)
}

// Înlocuire de aceeași lungime: indicii rămân ai textului original (BMP).
function spatii(p: string, s: number, e: number): string {
        if (e <= s) return p
        return p.slice(0, s) + ' '.repeat(Math.min(e, p.length) - s) + p.slice(Math.min(e, p.length))
}

const inchideri = new Map<string, RegExp>()

function cautaInchidere(p: string, nume: string, deLa: number): [number, number] | null {
        const cheie = nume.toLowerCase()
        let re = inchideri.get(cheie)
        if (!re) {
                re = new RegExp(`</(${cheie.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')})\\b[^>]*>`, 'gi')
                inchideri.set(cheie, re)
        }
        re.lastIndex = deLa
        const m = re.exec(p)
        return m && m.index !== undefined ? [m.index, m.index + m[0].length] : null
}

// Scanare liniară, echivalentul lui _scoate_blocuri: fiecare nume se caută o dată, de la poziția curentă.
// Blocul găsit devine spații, nu un singur spațiu: Python mută indicii, colorarea nu are voie.
function scoateBlocuri(p: string): string {
        const re = new RegExp(DESCHIDERE.source, 'gi')
        const blocuri: [number, number][] = []
        const memo = new Map<string, { start: number | null, end: number | null, epuizat: boolean }>()
        const scurte = new Map<string, string[]>()
        let scanat = 0
        let gt = -1
        let m: RegExpExecArray | null
        while ((m = re.exec(p)) !== null) {
                if (m.index < scanat) {
                        re.lastIndex = scanat
                        continue
                }
                const nume = m[1]
                const q = m.index + m[0].length
                const candidati: string[] = []
                if (granita(nume[nume.length - 1], q < p.length ? p[q] : undefined)) candidati.push(nume)
                const fam = FAMILIE.exec(nume)
                if (fam) {
                        let scurt = scurte.get(nume)
                        if (!scurt) {
                                scurt = []
                                for (let i = nume.length - 1; i > fam[0].length; i--) {
                                        if (granita(nume[i - 1], nume[i])) scurt.push(nume.slice(0, i))
                                }
                                scurte.set(nume, scurt)
                        }
                        for (const s of scurt) candidati.push(s)
                }
                if (!candidati.length) continue
                if (gt < q) {
                        gt = p.indexOf('>', q)
                        if (gt < 0) break
                }
                const dupa = gt + 1
                let inchis = false
                for (const n of candidati) {
                        let stare = memo.get(n)
                        if (!stare) {
                                stare = { start: null, end: null, epuizat: false }
                                memo.set(n, stare)
                        }
                        if (stare.start === null || stare.start < dupa) {
                                if (stare.epuizat) continue
                                const inch = cautaInchidere(p, n, dupa)
                                if (!inch) {
                                        stare.epuizat = true
                                        continue
                                }
                                stare.start = inch[0]
                                stare.end = inch[1]
                        }
                        blocuri.push([m.index, stare.end as number])
                        scanat = stare.end as number
                        re.lastIndex = scanat
                        inchis = true
                        break
                }
                if (!inchis) re.lastIndex = q
        }
        let out = p
        for (let i = blocuri.length - 1; i >= 0; i--) out = spatii(out, blocuri[i][0], blocuri[i][1])
        return out
}

function curata(p: string): string {
        p = scoateBlocuri(p)
        const notific = /<(?:task-notification|agent-message)\b[\s\S]*/i.exec(p)
        if (notific) p = spatii(p, notific.index, p.length)
        p = p.replace(COD, (m) => ' '.repeat(m.length))
        const cross = /<cross-session-message\s/gi
        let poz = 0
        while (poz <= p.length) {
                cross.lastIndex = poz
                const m = cross.exec(p)
                if (!m) return p
                const deLa = m.index + m[0].length
                const capat = p.indexOf('>', deLa)
                const sfarsit = capat >= 0 ? capat : p.length
                if (/\bfrom=/i.test(p.slice(deLa, sfarsit))) return spatii(p, m.index, p.length)
                if (capat < 0) return p
                poz = capat
        }
        return p
}

// Pozițiile [început, sfârșit) ale cuvântului magic care activează metoda.
export function potriviri(text: string): [number, number][] {
        if (text.includes('[SYSTEM NOTIFICATION - NOT USER INPUT]')) return []
        const curat = curata(text)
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
