Version 3.4.0 · Zuletzt aktualisiert 2026-12-03

# LittleBit (Quantisierung mit extrem wenigen Bits): Recherche

[English version](LittleBit.md)

Recherchedatum: 2026-12-03. Alle Quellen wurden an diesem Tag abgerufen. Sie stehen am Ende und werden als [n]
zitiert. Fakten stammen aus der zitierten Quelle. Mit **[Schluss]** markierter Text ist unsere eigene Folgerung. Mit
**[Unbestätigt]** markierter Text ließ sich nicht an einer Primärquelle prüfen.

Der Maintainer bat, LittleBit von Samsung Research für llmcf zu prüfen, zu bewerten und einzuplanen, und erwartet
„einen enormen mehrwert für speizielle anwendungen auf sbcs“ (besondere Anwendungen auf Einplatinenrechnern). Die
Entscheidungen stehen in Abschnitt 5.

## Inhalt

1. [Was LittleBit ist](#1-was-littlebit-ist)
2. [Wie ein Modell entsteht und was es kostet](#2-wie-ein-modell-entsteht-und-was-es-kostet)
3. [Qualität](#3-qualität)
4. [Ausführen: die Lücke zum Board](#4-ausführen-die-lücke-zum-board)
5. [Lizenz, Bezug und die Entscheidungen](#5-lizenz-bezug-und-die-entscheidungen)
6. [Bewertung für llmcf](#6-bewertung-für-llmcf)
7. [Offene Punkte](#7-offene-punkte)
8. [Quellen](#8-quellen)

---

## 1. Was LittleBit ist

- „LittleBit: Ultra Low-Bit Quantization via Latent Factorization“, Banseok Lee, Dongkyu Kim, Youngcheon You, Youngmin
  Kim (Samsung Research), NeurIPS 2025, arXiv 2506.13771 [2]. Ein Nachfolger, „LittleBit-2“ (arXiv 2603.00042, laut
  README ICML 2026), ergänzt eine interne latente Rotation und eine gemeinsame iterative Quantisierung „with no change to
  the deployed layer or inference cost“ [1][3].
- Jede Gewichtsmatrix wird in niedrigem Rang als W ≈ U Vᵀ zerlegt, U und V werden mit dem Vorzeichen binarisiert, und die
  Größe stellen gelernte FP16-Skalen je Zeile, je Spalte und je latenter Dimension wieder her; ein optionaler
  Residual-Pfad ergänzt ein zweites binäres Paar für den Näherungsfehler [2].
- Es zielt auf „as low as 0.1 bits per weight“; das Paper nennt Llama2-13B unter 0,9 GB, etwa 31-mal kleiner als FP16 [2].

## 2. Wie ein Modell entsteht und was es kostet

- Quantisierungsbewusstes Training mit Wissensdestillation vom Modell in voller Genauigkeit, keine Quantisierung nach
  dem Training: ein KL-Verlust auf den Ausgaben und ein MSE-Verlust auf Zwischenschichten, mit WikiText-2 und Teilen von
  C4, Sequenzlänge 2048, 5 Epochen [2].
- Das Beispiel des README trainiert Llama-2-7B mit DeepSpeed ZeRO-3 auf 4 GPUs (`--num_gpus=4`, eine einzelne GPU geht
  auch), Python 3.12, CUDA 12.4.1, `torch==2.8.0+cu124`, `transformers==4.51.*` [1]. Weder README noch Paper nennen den
  GPU-Typ, die GPU-Stunden oder die Laufzeit **[Unbestätigt]**.
- Modellfamilien laut README: OPT, Llama 1 bis 3, Phi-4, Qwen2.5, QwQ, Qwen3, Gemma 2 und 3; die Tabellen des Papers
  decken Llama, Llama 2, Llama 3, OPT, Phi-4 und QwQ von 1,3B bis 32B ab [1][2].
- **[Schluss]** Das ist ein Trainingsjob auf einer NVIDIA-GPU des eigenen Rechners der Person (oder einer gemieteten),
  eher Stunden als Minuten je Modell; er passt zum Build-Rechner von llmcf, nicht zum Board.

## 3. Qualität

WikiText-2-Perplexität aus Tabelle 1 des Papers (niedriger ist besser; FP16: Llama2-7B 5,47, Llama2-13B 4,88) [2]:

| Bits je Gewicht | Llama2-7B | Llama2-13B |
|---|---|---|
| 1,0 | 9,03 | 8,17 |
| 0,8 | 9,44 | 8,52 |
| 0,55 | 10,09 | 9,16 |
| 0,3 | 11,50 | 10,33 |
| 0,1 | 15,92 | 15,09 |

Bei 0,55 Bit erreicht das Verfahren STBLLM (nach dem Training) 38,73 und 16,88 [2]. Der Text des Papers nennt für
LittleBit bei 0,55 Bit auf Llama2-7B 10,47, wo die Tabelle 10,09 zeigt **[Unbestätigt]**.

**[Schluss]** Weit unter 1 Bit je Gewicht bleibt ein Modell brauchbar, wo Verfahren nach dem Training zusammenbrechen,
aber es ist deutlich schlechter als ein 4-Bit-GGUF; der Wert liegt dort, wo der Speicher die harte Grenze ist (ein
größeres Modell auf einem Board mit wenig RAM), nicht bei der Qualität.

## 4. Ausführen: die Lücke zum Board

- Die Inferenz im Paper läuft über „a custom 1-bit GEMV CUDA kernel“; die 11,6-fache Beschleunigung gegenüber FP16 ist
  eine Kernel-Messung auf einer A100 [2]. Das Paper sagt, der Kernel „has not yet reached the optimization level of
  industry-standard libraries“ [2].
- Weder README noch Paper nennen eine Laufzeit für CPU, ARM, llama.cpp, GGUF oder Edge-Geräte oder ein Exportformat
  [1][2]. Neuere Commits falten die Skalenvektoren beim Laden auf CUDA in die binären Faktoren [4].
- **[Schluss]** Ein LittleBit-Modell läuft heute auf keinem Rockchip-, Raspberry-Pi- oder anderen ARM-Board. Um es dort
  zu nutzen, braucht llmcf eine eigene Laufzeit für die zerlegte binäre Schicht (Y = ((((X⊙g)·V_sign)⊙ℓ)·U_signᵀ)⊙h, zwei
  binäre Matrixprodukte und elementweise Skalen, aus den Gleichungen des Papers): auf der CPU mit ARM NEON (Bitzählung) und
  später auf einer NPU, dazu ein eigenes Dateiformat. Diese Laufzeit ist eigene Arbeit von llmcf nach dem Paper, nie der
  Code von LittleBit.

## 5. Lizenz, Bezug und die Entscheidungen

- Der Code steht unter CC BY-NC 4.0: „for NonCommercial purposes only“ [5]. Das Paper auf arXiv steht unter CC
  BY-NC-ND 4.0 [2]. llmcf ist MIT, also kann der Code von LittleBit nie Teil des Repositorys oder der Pakete von llmcf
  sein **[Schluss]**.
- Das Repository hat keine Releases und keine Tags (nur den Zweig `main`, neuester Commit 8d119d3 vom 2026-12-03) [4].
- Die Entscheidungen des Maintainers vom 2026-12-03 ([Entscheidung](../DESIGN_DE.md#decision-round-133)):
  - „wir wollen das hier ebenfalls einbauen (prüfe es, bewerte es und pack es auf die roadmap) ich denke es bringt einen
    enormen mehrwert für speizielle anwendungen auf sbcs...“;
  - „der installer soll das es aus das release oullen (falls wir das dürfen, sonst müsssten wir es nachbauen...) damit
    immer die neuste release version aus dem originak repo genommen wird, daann brauchen wir keinen fork und müssen es
    nicht selbst bauen (nie 1 zu 1 in unseren code übernehmen!) nicht kopieren“.
  - Gelesen als: llmcf kopiert, forkt und liefert LittleBit nie; der Installer holt es aus dem eigenen Repository von
    Samsung auf den Rechner der Person, nach ihrem Ja zur Lizenz (nur nicht-kommerzielle Nutzung), in einen eigenen
    Ordner; wo etwas neu gebaut werden muss (die Laufzeit des Boards), ist es eine eigene Umsetzung von llmcf nach dem
    Paper.
  - Zur Version: „ja, hybrid, der jeweils neueste Commit von main: immer aktuell und ab dem ersten offiziellen
    Release das neueste Release“. Gelesen als: der neueste Commit von `main`, bis Samsung ein Release veröffentlicht,
    danach das neueste Release.

## 6. Bewertung für llmcf

| Punkt | Bewertung |
|---|---|
| Nutzen | Hoch für eine Nische: ein viel größeres Modell im RAM eines Boards (ein 7B- bis 13B-Modell unter 1 GB), wo ein 4-Bit-GGUF nicht passt, bei deutlichem Qualitätsverlust. |
| Ein Modell machen | Ein QAT-Job auf der NVIDIA-GPU des Build-Rechners, geholt aus dem Original-Repository; llmcf ergänzt den Job, den Fortschritt und das Ergebnis wie bei jedem Build. |
| Auf dem Board ausführen | Heute nicht möglich: Es gibt keine Laufzeit für ARM oder NPU. Das ist der größte Teil der Arbeit und eigener Code von llmcf. |
| Lizenz | Nur nicht-kommerziell. Geholt auf dem Rechner der Person, mit gezeigter Lizenz und ihrem Ja; nie im Repository oder in den Paketen von llmcf. |
| Bezug | Es gibt noch keine Releases. Entschieden: der neueste Commit von `main`, ab dem ersten offiziellen Release das neueste Release; das Ja der Person nennt ihn und dass llmcf ihn nicht geprüft hat, und Hash und Datum werden gehalten. |
| Risiko | Eine Forschungs-Codebasis mit zehn Commits; CUDA und exakte torch-Pins; ob Samsung Patente auf das Verfahren hält, ist nicht bekannt **[Unbestätigt]**. |

## 7. Offene Punkte

- GPU-Typ, Speicher und Stunden, die ein QAT-Lauf eines Board-großen Modells (0,5B bis 3B) braucht: zu messen.
- Ob veröffentlichte LittleBit-Checkpoints existieren (Hugging Face wurde nicht geprüft).
- Patente auf das Verfahren.

## 8. Quellen

1. SamsungLabs/LittleBit, README, https://github.com/SamsungLabs/LittleBit
2. Lee, Kim, You, Kim, „LittleBit: Ultra Low-Bit Quantization via Latent Factorization“, arXiv:2506.13771 (v5), https://arxiv.org/abs/2506.13771
3. Lee, Kim, „LittleBit-2: Maximizing the Spectral Energy Gain in Sub-1-Bit LLMs via Latent Geometry Alignment“, arXiv:2603.00042, https://arxiv.org/abs/2603.00042
4. SamsungLabs/LittleBit, Commits auf `main`, https://github.com/SamsungLabs/LittleBit/commits/main/
5. SamsungLabs/LittleBit, LICENSE (CC BY-NC 4.0), https://github.com/SamsungLabs/LittleBit/blob/main/LICENSE
