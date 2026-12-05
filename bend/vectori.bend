import Base
import ./generat.bend as G
import ./tranzitii.bend as M

def text(xs: List<Bool>) -> String:
  match xs:
    case Nil{}:
      ""
    case Con{h, Nil{}}:
      U32.show(Bool.to_u32(h))
    case Con{h, t}:
      U32.show(Bool.to_u32(h)) ++ " " ++ text(t)

def main() -> IO(Unit):
  a b c d e f = M.rand(G.Aprobat{}) M.rand(G.Asteapta{}) M.rand(G.Blocat{})
    M.rand(G.Coordonare{}) M.rand(G.Esuat{}) M.rand(G.Ruleaza{})
  do IO<Unit>:
    IO.print(text(a))
    IO.print(text(b))
    IO.print(text(c))
    IO.print(text(d))
    IO.print(text(e))
    IO.print(text(f))
