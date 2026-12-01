"use strict";
var __assign = (this && this.__assign) || function () {
    __assign = Object.assign || function(t) {
        for (var s, i = 1, n = arguments.length; i < n; i++) {
            s = arguments[i];
            for (var p in s) if (Object.prototype.hasOwnProperty.call(s, p))
                t[p] = s[p];
        }
        return t;
    };
    return __assign.apply(this, arguments);
};
var __awaiter = (this && this.__awaiter) || function (thisArg, _arguments, P, generator) {
    function adopt(value) { return value instanceof P ? value : new P(function (resolve) { resolve(value); }); }
    return new (P || (P = Promise))(function (resolve, reject) {
        function fulfilled(value) { try { step(generator.next(value)); } catch (e) { reject(e); } }
        function rejected(value) { try { step(generator["throw"](value)); } catch (e) { reject(e); } }
        function step(result) { result.done ? resolve(result.value) : adopt(result.value).then(fulfilled, rejected); }
        step((generator = generator.apply(thisArg, _arguments || [])).next());
    });
};
var __generator = (this && this.__generator) || function (thisArg, body) {
    var _ = { label: 0, sent: function() { if (t[0] & 1) throw t[1]; return t[1]; }, trys: [], ops: [] }, f, y, t, g = Object.create((typeof Iterator === "function" ? Iterator : Object).prototype);
    return g.next = verb(0), g["throw"] = verb(1), g["return"] = verb(2), typeof Symbol === "function" && (g[Symbol.iterator] = function() { return this; }), g;
    function verb(n) { return function (v) { return step([n, v]); }; }
    function step(op) {
        if (f) throw new TypeError("Generator is already executing.");
        while (g && (g = 0, op[0] && (_ = 0)), _) try {
            if (f = 1, y && (t = op[0] & 2 ? y["return"] : op[0] ? y["throw"] || ((t = y["return"]) && t.call(y), 0) : y.next) && !(t = t.call(y, op[1])).done) return t;
            if (y = 0, t) op = [op[0] & 2, t.value];
            switch (op[0]) {
                case 0: case 1: t = op; break;
                case 4: _.label++; return { value: op[1], done: false };
                case 5: _.label++; y = op[1]; op = [0]; continue;
                case 7: op = _.ops.pop(); _.trys.pop(); continue;
                default:
                    if (!(t = _.trys, t = t.length > 0 && t[t.length - 1]) && (op[0] === 6 || op[0] === 2)) { _ = 0; continue; }
                    if (op[0] === 3 && (!t || (op[1] > t[0] && op[1] < t[3]))) { _.label = op[1]; break; }
                    if (op[0] === 6 && _.label < t[1]) { _.label = t[1]; t = op; break; }
                    if (t && _.label < t[2]) { _.label = t[2]; _.ops.push(op); break; }
                    if (t[2]) _.ops.pop();
                    _.trys.pop(); continue;
            }
            op = body.call(thisArg, _);
        } catch (e) { op = [6, e]; y = 0; } finally { f = t = 0; }
        if (op[0] & 5) throw op[1]; return { value: op[0] ? op[1] : void 0, done: true };
    }
};
var __spreadArray = (this && this.__spreadArray) || function (to, from, pack) {
    if (pack || arguments.length === 2) for (var i = 0, l = from.length, ar; i < l; i++) {
        if (ar || !(i in from)) {
            if (!ar) ar = Array.prototype.slice.call(from, 0, i);
            ar[i] = from[i];
        }
    }
    return to.concat(ar || Array.prototype.slice.call(from));
};
Object.defineProperty(exports, "__esModule", { value: true });
exports.register = void 0;
exports.potriviri = potriviri;
// „superboris” se colorează literă cu literă în curcubeu, ca „ultrathink”, doar acolo unde va și activa
// metoda: cuvântul gol, scris de utilizator. O mențiune între ghilimele, backtick-uri sau paranteze, o cale,
// o formă cu sufix (superboris-ul, superboris_demo) sau un bloc de cod nu activează nimic, deci nu se colorează.
// Activarea (contextul pentru Claude) o face hook-ul UserPromptSubmit din settings.json, superboris_hook.py,
// cu același tipar; tests/test_hook.py verifică pe aceleași mesaje că cele două dau același răspuns.
var CULORI = ['#ff5f5f', '#ff9f43', '#ffd93d', '#6bcb77', '#4d96ff', '#9b5de5', '#f15bb5'];
var TIPAR = "(?<![A-Za-z0-9_/.~\\-`'\"„“”‘’«(\\[\\\\{‹])superboris(?![A-Za-z0-9_\\-`'\"“”’»)\\]}›]|[./\\\\][A-Za-z0-9_])";
var COD = /```[\s\S]*?```|`[^`\n]*`/g;
// aceeași ordine ca superboris_hook.curata; local-command- înainte de command-
var DESCHIDERE = /<(task-notif[iİı]cat[iİı]on|agent-message|cross-sess[iİı]on-message|system-rem[iİı]nder|pasted_content|local-command-[a-zİı-]+|command-[a-zİı-]+)/giu;
var FAMILIE = /^(?:local-command-|command-)/i;
var CUVANT = /[\p{L}\p{N}_]/u;
var inchideri = new Map();
function granita(a, b) {
    return CUVANT.test(a) !== CUVANT.test(b === undefined ? '' : b);
}
function spatii(p, s, e) {
    if (e <= s)
        return p;
    var pana = Math.min(e, p.length);
    return p.slice(0, s) + ' '.repeat(pana - s) + p.slice(pana);
}
// Python re.I folosește litere mici simple pentru backreferințe, nu plierea Unicode integrală.
function minuscul(nume) {
    return nume.toLowerCase().replace(/i\u0307/gu, 'i');
}

function cautaInchidere(p, nume, deLa) {
    var cheie = minuscul(nume);
    var re = inchideri.get(cheie);
    if (!re) {
        var limita = (CUVANT.test(cheie.slice(-1)) ? '(?!' : '(?=') + CUVANT.source + ')';
        re = new RegExp('</(' + cheie.replace(/[iı]/g, '[iİı]') + ')' + limita + '[^>]*>', 'giu');
        inchideri.set(cheie, re);
    }
    re.lastIndex = deLa;
    var m;
    while ((m = re.exec(p)) !== null) {
        if (minuscul(m[1]) === cheie)
            return [m.index, m.index + m[0].length];
        re.lastIndex = m.index + 1;
    }
    return null;
}
// Scanare liniară, echivalentul lui _scoate_blocuri. Blocul devine spații de aceeași lungime.
function scoateBlocuri(p) {
    var re = new RegExp(DESCHIDERE.source, DESCHIDERE.flags);
    var blocuri = [];
    var memo = new Map();
    var scurte = new Map();
    var scanat = 0;
    var gt = -1;
    var m;
    while ((m = re.exec(p)) !== null) {
        if (m.index < scanat) {
            re.lastIndex = scanat;
            continue;
        }
        var nume = m[1];
        var q = m.index + m[0].length;
        var candidati = [];
        var urmator = p.codePointAt(q);
        if (granita(nume[nume.length - 1], urmator === undefined ? undefined : String.fromCodePoint(urmator)))
            candidati.push(nume);
        var fam = FAMILIE.exec(nume);
        if (fam) {
            var scurt = scurte.get(nume);
            if (!scurt) {
                scurt = [];
                for (var i = nume.length - 1; i > fam[0].length; i--) {
                    if (granita(nume[i - 1], nume[i]))
                        scurt.push(nume.slice(0, i));
                }
                scurte.set(nume, scurt);
            }
            for (var _s = 0; _s < scurt.length; _s++)
                candidati.push(scurt[_s]);
        }
        if (!candidati.length)
            continue;
        if (gt < q) {
            gt = p.indexOf('>', q);
            if (gt < 0)
                break;
        }
        var dupa = gt + 1;
        var inchis = false;
        for (var _c = 0; _c < candidati.length; _c++) {
            var n = candidati[_c];
            var stare = memo.get(n);
            if (!stare) {
                stare = { start: null, end: null, epuizat: false };
                memo.set(n, stare);
            }
            if (stare.start === null || stare.start < dupa) {
                if (stare.epuizat)
                    continue;
                var inch = cautaInchidere(p, n, dupa);
                if (!inch) {
                    stare.epuizat = true;
                    continue;
                }
                stare.start = inch[0];
                stare.end = inch[1];
            }
            blocuri.push([m.index, stare.end]);
            scanat = stare.end;
            re.lastIndex = scanat;
            inchis = true;
            break;
        }
        if (!inchis)
            re.lastIndex = q;
    }
    var bucati = [];
    var ultim = 0;
    for (var _b = 0; _b < blocuri.length; _b++) {
        var s = blocuri[_b][0], e = blocuri[_b][1];
        bucati.push(p.slice(ultim, s), ' '.repeat(e - s));
        ultim = e;
    }
    bucati.push(p.slice(ultim));
    return bucati.join('');
}
function curata(p) {
    p = scoateBlocuri(p);
    var notific = /<(?:task-notif[iİı]cat[iİı]on|agent-message)(?![\p{L}\p{N}_])/iu.exec(p);
    if (notific)
        p = spatii(p, notific.index, p.length);
    COD.lastIndex = 0;
    p = p.replace(COD, function (m) { return ' '.repeat(m.length); });
    var cross = /<cross-sess[iİı]on-message[\u0009-\u000d\u001c-\u0020\u0085\u00a0\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000]/giu;
    var poz = 0;
    while (poz <= p.length) {
        cross.lastIndex = poz;
        var m = cross.exec(p);
        if (!m)
            return p;
        var deLa = m.index + m[0].length;
        var capat = p.indexOf('>', deLa);
        var sfarsit = capat >= 0 ? capat : p.length;
        if (/(?<![\p{L}\p{N}_])from=/iu.test(p.slice(deLa, sfarsit)))
            return spatii(p, m.index, p.length);
        if (capat < 0)
            return p;
        poz = capat;
    }
    return p;
}
// Pozițiile [început, sfârșit) ale cuvântului magic care activează metoda.
function potriviri(text) {
    if (!/superboris/i.test(text) || text.includes('[SYSTEM NOTIFICATION - NOT USER INPUT]'))
        return [];
    var curat = curata(text);
    var gasite = [];
    // matchAll e un iterator: bucla veche pe .length nu vedea nicio potrivire
    var re = new RegExp(TIPAR, 'gi');
    var m;
    while ((m = re.exec(curat)) !== null) {
        gasite.push([m.index, m.index + m[0].length]);
        if (m[0].length === 0)
            re.lastIndex++;
    }
    return gasite;
}
function curcubeu(text) {
    var d = [];
    for (var _i = 0, _a = potriviri(text); _i < _a.length; _i++) {
        var _b = _a[_i], s = _b[0], e = _b[1];
        for (var i = s; i < e; i++) {
            d.push({ start: i, end: i + 1, color: CULORI[(i - s) % CULORI.length], bold: true });
        }
    }
    return d;
}
var register = function (on) {
    // tastare și lipire: decorațiile vin în răspunsul editării
    on('prompt.edit', function ($, e, next) { return __awaiter(void 0, void 0, void 0, function () {
        var r, d;
        var _a;
        return __generator(this, function (_b) {
            switch (_b.label) {
                case 0: return [4 /*yield*/, next(e)];
                case 1:
                    r = _b.sent();
                    d = curcubeu(r.text);
                    return [2 /*return*/, d.length ? __assign(__assign({}, r), { decorations: __spreadArray(__spreadArray([], ((_a = r.decorations) !== null && _a !== void 0 ? _a : []), true), d, true) }) : r];
            }
        });
    }); });
    // istoric, undo, completări: se pictează peste textul nou
    on('prompt.change', function ($, e, next) { return __awaiter(void 0, void 0, void 0, function () {
        var r, d;
        return __generator(this, function (_a) {
            switch (_a.label) {
                case 0: return [4 /*yield*/, next(e)];
                case 1:
                    r = _a.sent();
                    d = curcubeu(e.text);
                    if (d.length)
                        void $.prompt.paint({ text: e.text, decorations: d });
                    return [2 /*return*/, r];
            }
        });
    }); });
    // anunțul apare doar la mesajele scrise de om (nu la notificări de sarcini, declanșări programate etc.);
    // dacă ceva de aici dă greș, mesajul trece mai departe neschimbat
    on('prompt.submit', function ($, e, next) { return __awaiter(void 0, void 0, void 0, function () {
        var om;
        return __generator(this, function (_a) {
            om = e.origin.kind === 'composer' || e.origin.kind === 'bridge';
            if (om && potriviri(e.text).length) {
                $.ui.toast('SUPERBORIS: orchestrare activată (analiză → plan → graf de agenți în herdr)');
            }
            return [2 /*return*/, next(e)];
        });
    }); }).catch(function ($, e, next) { return next(e); });
};
exports.register = register;
