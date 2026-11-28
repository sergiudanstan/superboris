import Lean
import Superboris

/-! `lake exe axiome`: pentru fiecare teoremă din modulele `Superboris.*`, axiomele de care depinde demonstrația
ei (`Lean.collectAxioms`). Scrie la stdout JSON-ul `{"teoreme": n, "nestandard": [[teoremă, axiomă], …]}`; singurele
axiome admise sunt `propext`, `Classical.choice` și `Quot.sound`. Un `sorry` apare aici ca `sorryAx`, iar un
`native_decide` ca `Lean.ofReduceBool`, deci testul le prinde și dacă scapă de căutarea în text. -/

open Lean

instance : MonadEnv (StateM Environment) where
  getEnv := get
  modifyEnv f := modify f

def admise : List Name := [``propext, ``Classical.choice, ``Quot.sound]

def jsonSir (s : String) : String :=
  "\"" ++ (s.replace "\\" "\\\\" |>.replace "\"" "\\\"") ++ "\""

unsafe def main : IO Unit := do
  initSearchPath (← findSysroot)
  let env ← importModules #[{ module := `Superboris }] {} (trustLevel := 1024)
  let mut n := 0
  let mut rele : Array (Name × Name) := #[]
  for (nume, info) in env.constants.toList do
    let some idx := env.getModuleIdxFor? nume | continue
    let modul := env.header.moduleNames[idx.toNat]!
    unless (`Superboris).isPrefixOf modul do continue
    unless info matches .thmInfo _ do continue
    if nume.isInternal then continue
    n := n + 1
    let axs : Array Name := Id.run ((collectAxioms nume : StateM Environment (Array Name)).run' env)
    for ax in axs do
      unless admise.contains ax do rele := rele.push (nume, ax)
  let perechi := rele.toList.map fun (t, a) => s!"[{jsonSir t.toString}, {jsonSir a.toString}]"
  IO.println s!"\{\"teoreme\": {n}, \"nestandard\": [{", ".intercalate perechi}]}"
