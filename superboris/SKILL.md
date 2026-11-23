---
name: superboris
description: Cuvânt magic al utilizatorului. Când un mesaj conține „superboris” (oriunde, orice majuscule), se activează metodologia completă de orchestrare dinamică a skill-ului graf (Prompts → Agents → Loops → Graphs → Agents That Build Agents), pe sarcina din mesaj. Hook-ul UserPromptSubmit injectează automat instrucțiunea; skill-ul acesta e și apelabil cu /superboris <sarcina>.
---

# superboris

Mesajul conține „superboris”, deci sarcina din mesaj (fără cuvântul magic) se rulează cu metodologia **graf**:
1. Invocă skill-ul `graf` și urmează-l întocmai.
2. Rulează `graf.py auto "<sarcina, completă, cu contextul știut>" ~/Downloads/<nume_scurt>`, în fundal.
   Se adaugă `--fara-aprobare` dacă mesajul spune „auto”, „fără aprobare” sau „direct”.
3. Graful e dinamic: plannerul îl construiește, Meta-Agentul (Opus 5.5 high) îl adaptează în fiecare etapă, criticii sunt încrucișați, iar predarea și escaladarea sunt automate.
4. La exit 3 arăți graful pentru aprobare. La exit 0 verifici rezultatul și raportezi. La exit 2 intervii.

Culoarea curcubeu din câmpul de scriere vine din modul din acest folder (`hooks/register.ts`).
