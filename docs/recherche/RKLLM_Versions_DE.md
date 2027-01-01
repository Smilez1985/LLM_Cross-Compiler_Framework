Version 3.4.0 · Stand 2027-01-01

# RKLLM 1.x und 2.x nebeneinander

[English version](RKLLM_Versions.md)

Recherchedatum: 2027-01-01. Die Quellen stehen am Ende und werden als [n] zitiert. Fakten stammen aus der zitierten
Quelle oder aus dem Lesen der veröffentlichten Dateien beim genannten Tag. Text mit **[Schluss]** ist unsere eigene
Folgerung, Text mit **[Unbestätigt]** ließ sich nicht prüfen. Auf einem Board ist nichts gelaufen, und es wurde kein
Modell umgewandelt.

Die Frage: RKLLM 2.0.0 kann Modelle aus einem Toolkit 1.x nicht laden. Was braucht es, um beides zu unterstützen?

## Inhalt

1. [Die kurze Antwort](#1-die-kurze-antwort)
2. [Was nicht zusammenpasst](#2-was-nicht-zusammenpasst)
3. [Woran man die Dateien unterscheidet](#3-woran-man-die-dateien-unterscheidet)
4. [Was 2.0.0 bringt](#4-was-200-bringt)
5. [Das Board: Laufzeit und Treiber](#5-das-board-laufzeit-und-treiber)
6. [Was llmcf am Recherchetag hatte](#6-was-llmcf-am-recherchetag-hatte)
7. [Was das für llmcf bedeutet](#7-was-das-für-llmcf-bedeutet)
8. [Quellen](#8-quellen)

---

## 1. Die kurze Antwort

- Beides lässt sich unterstützen, aber nicht mit einer Bibliothek: Jedes Modell braucht die Laufzeit seiner eigenen
  Hauptversion, in einem eigenen Prozess.
- Es gibt keinen Weg, aus einer 1.x-Datei eine 2.x-Datei zu machen. Sie muss aus dem ursprünglichen Modell neu
  umgewandelt werden [1]. Wer nur die fertige `.rkllm`-Datei hat, braucht weiterhin 1.x.
- Die Version lässt sich aus den ersten acht Bytes der Datei lesen, ohne irgendein Toolkit.
- Auf dem Build-Rechner kostet das zweite Toolkit wenig: Beide Versionen verlangen genau dieselben Python-Pakete.

## 2. Was nicht zusammenpasst

| Was | 1.3.1 | 2.0.0 |
|---|---|---|
| Erschienen | 2026-09-29 | 2026-12-22 |
| Lädt Modelle eines Toolkits 1.x | ja | nein, sie müssen neu umgewandelt werden [1] |
| Lädt Modelle des Toolkits 2.0.0 | nein: Die Laufzeit lehnt eine Datei aus einem neueren Toolkit ab [3] | ja |
| `update_rkllm()` im Toolkit | nur für Dateien der Version 1.0.2 [4] | entfernt [5] |
| Programm, das für die andere Version gebaut ist | muss neu gebaut werden | muss neu gebaut werden [1] [6] |
| Kontextlänge | beim Umwandeln festgelegt (`max_context`, höchstens 16.384) [4] | beim Start des Modells gesetzt (`max_context_len`, 512 ohne Angabe) [6] |
| Name der Bibliothek | `librkllmrt.so` | `librkllmrt.so` |

Die Funktionen heißen in beiden Bibliotheken gleich [3]. Die Daten, die sie bekommen, passen nicht zusammen: `RKLLMInput`
hat zwei Felder mehr, und `RKLLMInferParam` hat einen neuen Zeiger vor `keep_history` [6]. Ein für 1.3.1 gebautes Programm
startet also mit der Bibliothek 2.0.0 und übergibt ihr dann falsche Werte. Da beide Bibliotheken denselben Namen tragen,
bricht ein Austausch der Datei in `/usr/lib` jedes 1.x-Programm auf dem Board, ohne dass der Lader etwas meldet.
**[Schluss]**

## 3. Woran man die Dateien unterscheidet

Eine `.rkllm`-Datei beginnt mit den Bytes `da ee b3 36`, danach folgt eine Zahl aus vier Bytes (Little Endian). Diese Zahl
ist in jeder gelesenen 1.x-Datei 3 und in jeder 2.x-Datei 4:

| Datei (Hugging Face) | Version laut Autor | Zahl |
|---|---|---|
| `Pelochus/qwen-1_8B-rk3588` | 1.0.0 | 3 |
| `Liao00a00/Qwen2.5-1.5B-Instruct-RKLLM-RK3588-W8A8` | 1.3.1 | 3 |
| `HanzoHuang/Qwen3-0.6B-RKLLM` | 1.3.1 | 3 |
| `HanzoHuang/MiniCPM5-1B-RKLLM` | 1.3.1 | 3 |
| `JasonYANG170/Qwen3.5-2B-RKNN-RKLLM` | 2.0.0 | 4 |
| `JasonYANG170/Qwen3.5-4B-RKLLM` | 2.0.0 | 4 |
| `ShiWarai/qwen3.5-2b-rkllm-rk3588-w4a8` | 2.0.0 | 4 |

Rockchip dokumentiert diese Zahl nicht, eine spätere Version kann sie also ändern. Eine unbekannte Zahl muss als unbekannt
gemeldet werden, nie geraten. Die genaue Toolkit-Version (1.2.3 oder 1.3.1) lässt sich so nicht lesen.

## 4. Was 2.0.0 bringt

Typen je SoC (Handbücher [4] [6]):

| SoC | 1.3.1 | 2.0.0 |
|---|---|---|
| RK3588 | `w8a8`, `w8a8_g128`, `w8a8_g256`, `w8a8_g512` | dieselben, dazu `w4a8`, `w4a16`, auch gemischt mit `w8a8` |
| RK3576, RV1126B | `w4a16`, `w4a16_g32`, `w4a16_g64`, `w4a16_g128`, `w8a8` | dieselben |
| RK3562 | `w8a8`, `w4a8_g32`, `w4a16_g32`, `w4a16_g64`, `w4a16_g128` | dieselben |

Rockchips eigene Messungen, 128 Token Eingabe und 64 Ausgabe, Erzeugung in Token pro Sekunde und Spitzenspeicher in MB
oder MiB, wie die Tabellen es nennen [7]:

| SoC, Modell | 1.3.1 | 2.0.0, gleicher Typ | 2.0.0, `w4a8` |
|---|---|---|---|
| RK3588, Qwen3 0.6B | `w8a8`: 32,9 (791) | 40,0 (789) | 54,5 (585) |
| RK3588, Qwen3.5 4B | `w8a8`: 6,2 (4576) | 6,6 (4480) | 10,8 (2783) |
| RK3588, Gemma 4 E2B | `w8a8`: 11,1 (2499) | 11,6 (2525) | 17,8 (1625) |
| RK3576, Qwen3.5 0.8B | `w4a16`: 18,8 (690) | 24,2 (674) | nicht verfügbar |
| RK3576, Gemma 4 E2B | `w4a16`: 9,2 (1463) | 9,6 (1472) | nicht verfügbar |

Die zwei Tabellen wurden nicht unter gleichen Bedingungen gemessen (die von 1.3.1 mit `optimization_level` 0, die von 2.0.0
auf dem RK3588 mit 1). Die Unterschiede zeigen eine Richtung und sind kein Versprechen. Was bleibt, ist der große Schritt
auf dem RK3588: 4-Bit-Gewichte brauchen bei einem 4B-Modell rund 40 Prozent weniger Speicher. Zur Qualität der
4-Bit-Typen nennt Rockchip keine Zahlen.

Unabhängige Messungen zu 2.0.0 fanden sich nicht. Die Version war am Recherchetag zehn Tage alt; das Projekt rkllama plant
einen Versuch auf einem Branch und hat ihn noch nicht ausgeführt [8].

## 5. Das Board: Laufzeit und Treiber

- Beide Handbücher verlangen den NPU-Treiber 0.9.8 [4] [6], und beide Versionen liefern dasselbe Treiberpaket mit
  (`rknpu_driver_0.9.8_20241009`) [2].
- Die Bibliothek von 2.0.0 enthält die Meldung „independent adapter requires rknpu driver >=0.9.6“ und eine, die für einen
  Teil ihrer Speicherverwaltung 0.9.7 nennt [3]. Was sie darunter tut, wurde nicht ausprobiert. **[Unbestätigt]**
- Beide Bibliotheken brauchen glibc 2.17 und `libgomp` [3], jedes übliche Board-Image genügt also.
- Zwei Bibliotheken in zwei Ordnern, jeder Prozess mit der, die er braucht, ist unter Linux der übliche Weg. **[Schluss]**
  Ob ein 1.x- und ein 2.x-Prozess die NPU gleichzeitig nutzen können, ist nicht dokumentiert. **[Unbestätigt]**
- Rockchips Server von 2.0.0 ist ein C++-Programm mit OpenAI-kompatibler Schnittstelle; er hat weder Anmeldung noch TLS
  [9]. Der von 1.3.1 ist ein Python-Skript (Flask oder Gradio). Das Framework rkllama steht bei 1.3.1 [8].

- Plattformen beider Versionen: die Reihen RK3588, RK3576, RK3562 und RV1126B [1]. RK3566 und RK3568 gehören nicht dazu;
  ihre NPU führt RKNN-Modelle aus, und ein Sprachmodell läuft auf ihrer CPU.
- Die Bibliothek steht unter einer Lizenz nach Art von BSD: Sie darf als Binärdatei weitergegeben werden, wenn der Vermerk
  mitkommt [10].

## 6. Was llmcf am Recherchetag hatte

- Das Rockchip-Target baut nur mit RKLLM-Toolkit 1.3.1.
- Die Prüfung vor dem Build vergleicht die Laufzeit des Boards mit dieser Version. Eine andere Hauptversion erkennt sie,
  sagt aber nur, dass die Laufzeit nicht passt. Den NPU-Treiber vergleicht sie bei RKLLM nicht, weil damals kein Minimum
  bekannt war; die Handbücher nennen 0.9.8.
- Eine `.rkllm`-Datei wird mit dem Hinweis auf das Board kopiert, sie mit einer RKLLM-Laufzeit zu starten. Weder die Version
  der Datei noch die der Laufzeit wird verglichen, und llmcf installiert keine RKLLM-Laufzeit.
- Die Kurznamen `int4`, `q4` und ähnliche bedeuten `w4a16`; das lehnt 1.3.1 auf dem RK3588 ab, und 2.0.0 nimmt es an.

## 7. Was das für llmcf bedeutet

1. **Bauen:** beide Toolkits im Image, 2.0.0 als Voreinstellung und 1.3.1 zur Wahl. Ihre Listen benötigter Pakete sind
   identisch [5], sie können sich also eine Umgebung teilen, und nur das Toolkit selbst ist doppelt da (etwa 7 MB als
   Download). **[Schluss]** Die Wahl bestimmt, welche Typen ein SoC anbietet und ob die Kontextlänge beim Build (1.x) oder
   beim Start (2.x) gefragt wird.
2. **Erkennen:** Die Zahl in der Datei nennt die Hauptversion, bei eigenen Builds und bei heruntergeladenen Dateien. Ein
   Modell und eine Laufzeit, die nicht zusammengehören, werden abgelehnt, bevor etwas kopiert wird.
3. **Board:** Die passende Laufzeit kommt mit dem Modell, 1.x und 2.x in eigenen Ordnern. Die Bibliothek in `/usr/lib` wird
   nie ersetzt.
4. **Treiber:** bei beiden Versionen eine Warnung unter 0.9.8. Ein harter Stopp erst nach einem Test auf einem Board.

Bevor das als funktionierend gilt, braucht es ein Board mit RK3588 oder RK3576: ein Modell jeder Version, erst
nacheinander, dann beide gleichzeitig.

## 8. Quellen

1. https://github.com/airockchip/rknn-llm/blob/release-v2.0.0/README.md (Upgrading from v1.x)
2. https://github.com/airockchip/rknn-llm (Tags release-v1.3.1 und release-v2.0.0, CHANGELOG.md, rknpu-driver)
3. `rkllm-runtime/Linux/librkllm_api/aarch64/librkllmrt.so` beider Tags, gelesen mit readelf, nm und strings
4. https://github.com/airockchip/rknn-llm/blob/release-v1.3.1/doc/Rockchip_RKLLM_SDK_EN_1.3.1.pdf
5. `rkllm_toolkit-1.3.1` und `rkllm_toolkit-2.0.0` (cp311-Wheels beider Tags: METADATA, rkllm/api/rkllm.py)
6. https://github.com/airockchip/rknn-llm/blob/release-v2.0.0/doc/Rockchip_RKLLM_SDK_EN_2.0.0.pdf und rkllm.h beider Tags
7. `benchmark.md` beider Tags
8. https://github.com/Ftelf/rkllama/issues/457
9. https://github.com/airockchip/rknn-llm/blob/release-v2.0.0/examples/rkllm_server_demo/README.md
10. https://github.com/airockchip/rknn-llm/blob/release-v2.0.0/LICENSE (dieselbe Datei in release-v1.3.1)
