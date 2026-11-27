import Superboris

/-!
# Axiomele teoremelor-cheie (tests/test_lean.py)

Testul cere ca fiecare teoremă de mai jos să depindă cel mult de `propext` și `Quot.sound`. O teoremă care ar folosi
`sorry` (apare ca `sorryAx`), `native_decide` (`Lean.ofReduceBool`) sau o axiomă proprie e prinsă aici.
Nu face parte din biblioteca construită de `lake build`.
-/

#print axioms Superboris.aprobat_doar_dupa_ruleaza
#print axioms Superboris.aprobat_doar_dupa_ruleaza_de_la_reluare
#print axioms Superboris.refuzate
#print axioms Superboris.reluare_mereu_permisa
#print axioms Superboris.cvorum_nu_porneste_inainte
#print axioms Superboris.cvorum_porneste_cu_toate_aprobate
#print axioms Superboris.cvorum_blocheaza_doar_fara_sansa
#print axioms Superboris.fara_cvorum_porneste_doar_cu_toate
#print axioms Superboris.fara_cvorum_porneste_cu_toate
#print axioms Superboris.Jurnal.log_pastreaza_lantul
#print axioms Superboris.Jurnal.modificare_prinsa
#print axioms Superboris.Jurnal.ultimul_rand_nu_e_prins_fara_ancora
#print axioms Superboris.Jurnal.cu_ancora_modificare_prinsa
#print axioms Superboris.Jurnal.dupa_ancora_nu_e_prins
#print axioms Superboris.tranzitii_spec
#print axioms Superboris.pending_spec
#print axioms Superboris.fara_cvorum_blocheaza_iff
#print axioms Superboris.asteapta_doar_cu_dependente_in_lucru
#print axioms Superboris.Jurnal.ancora_peste_lungime_respinsa
#print axioms Superboris.inainte_de_coordonare
#print axioms Superboris.Jurnal.ancora_intacta_trece
