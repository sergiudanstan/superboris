"""Explicit SuperBoris aliases, scoped to a single graph."""
PROFILES = {
    f"superboris-{family}{suffix}": (family, transport)
    for family in ("claude", "codex", "agy")
    for suffix, transport in (("", "herdr"), ("-rex", "rex"))
}

def selection(value):
    if not isinstance(value, str) or value not in PROFILES:
        raise ValueError(f"rulare.profil: {value!r} (alias necunoscut)")
    return PROFILES[value]


def configure(cfg, family):
    if family is None:
        return cfg
    if family == "claude":
        ids = {n for n, a in cfg["agenti"].items() if a["kind"] == family}
        cfg["agenti"] = {n: a for n, a in cfg["agenti"].items() if n in ids}
        cfg["rutare"] = {k: [n for n in chain if n in ids] for k, chain in cfg["rutare"].items()}
        cfg["preluare"] = {k: [n for n in chain if n in ids] for k, chain in cfg.get("preluare", {}).items()}
        return cfg
    base = ("low", "medium", "high", "xhigh")
    names = [f"{family}-{level}" for level in base]
    model_args = (lambda level: ["--model", f"gemini-4-neon-{level}"]) if family == "agy" else (
        lambda level: ["-c", f'model_reasoning_effort="{level}"'])
    cfg["agenti"] = {n: {"kind": family, "args": model_args(e), "cota": family}
                    for n, e in zip(names, base)}
    cfg.setdefault("sandbox", {}).update({
        "codex": {"nivel": "os", "adauga": ["--sandbox", "workspace-write", "-c", "sandbox_workspace_write.network_access=false", "-a", "never"]},
        "agy": {"nivel": "partial", "adauga": ["--sandbox", "--mode", "accept-edits"]},
    })
    cfg["rutare"] = {k: list(names) for k in cfg["rutare"]}
    for k in ("planner", "analiza", "meta", "judecata"):
        cfg["rutare"][k].reverse()
    cfg["preluare"] = {"implicit": list(names[1:])}
    return cfg
