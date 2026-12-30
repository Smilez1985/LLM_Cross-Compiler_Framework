#!/usr/bin/env python3
"""
Auto-Tuning (Core/tuning.py: its plan, a measured type, the recommendation and the report) and what an interrupted build
says (Core/interrupted_build.py), in English and German. Sentences of utils/said.py: a window reads them in its own
language, the command line and an AI in English.
"""

TEXTS = {
    "en": {
        "tune.tight": "tight on the board's memory",
        "tune.too_big_yours": "does not fit the board's memory (your choice)",
        "tune.unknown": "memory estimate unknown ({why})",
        "tune.no_numbers": "no board memory or model size",
        "tune.per_tensor": "per-tensor types {types}",
        "tune.f16_unknown": "the F16 model (this computer's memory or the model's size is not known)",
        "tune.f16": "the F16 model",
        "tune.q8":
            "a Q8_0 made from the F16, whose {size} GB do not fit into three quarters of this computer's {memory} GB",
        "tune.noted": "{label} ({note})",
        "tune.candidates": "Candidates: {names}",
        "tune.reference": "Reference: {what}",
        "tune.evaluation":
            "Evaluation: {chunks} chunks of {ctx} tokens of the fixed evaluation text (English and German)",
        "tune.disk": "Disk at once: about {size} GB",
        "tune.verdict.good": "good",
        "tune.verdict.usable": "usable",
        "tune.verdict.below_floor": "below floor",
        "tune.verdict.unknown": "unknown",
        "tune.none_measured": "No candidate could be measured; the report lists why for each.",
        "tune.out.memory": "{label} does not fit the board's memory",
        "tune.out.quality": "{label} is below the quality floor (KLD {kld} > {floor})",
        "tune.out.speed": "{label} runs {speed} tokens/s on the board, below {floor}",
        "tune.none_qualifies": "No type qualifies: {why}.",
        "tune.best_fits":
            "{label}: the lowest KLD ({kld}, {verdict}) among the measured types that qualify; it fits the board",
        "tune.best_tight": (
            "{label}: the lowest KLD ({kld}, {verdict}) among the measured types that qualify; it is tight on the "
            "board (nothing measured fits with room)"),
        "tune.larger": "{label} measured {kld}, within the uncertainty, in a larger file",
        "tune.speed": "{speed} tokens/s measured on the board",
        "tune.speed_unknown": "its speed on the board is not measured yet",
        "tune.sentence": "{text}.",
        "tune.memory.fits": "memory fits",
        "tune.memory.tight": "memory tight",
        "tune.memory.does_not_fit": "memory does not fit",
        "tune.memory.unknown": "memory unknown",
        "tune.status.quantize_failed": "could not be quantized",
        "tune.status.measure_failed": "could not be measured",
        "tune.status.not_measured": "not measured (the run stopped before it)",
        "tune.status.other": "not measured",
        "tune.row_failed": "{label}: {what}; {memory}",
        "tune.row": "{label}: {size}, {memory}, KLD {kld} ± {unc} ({verdict}), top-1 {top1} %, {speed}",
        "tune.row_speed": "{speed} tokens/s on the board",
        "tune.row_no_speed": "speed not measured on the board",
        "tune.report": "Auto-Tuning of {model} for {board}",
        "tune.report_reference": "Reference: {what}; {chunks} chunks of {ctx} tokens of the fixed evaluation text",
        "tune.report_row": "  {row}",
        "tune.recommended": "Recommended: {why}",
        "tune.no_recommendation": "No recommendation: {why}",
        "tune.best_measured": "The best measured type is {label}.",
        "tune.how_speed": (
            "Speed: build a type and run the board benchmark on it; this report shows the measured tokens/s from "
            "then on."),
        "tune.note": "Note: {text}",
        "tune.no_recipe":
            "'{text}' is no per-tensor candidate: write TYPE+PATTERN=TYPE[,PATTERN=TYPE], e.g. Q4_K_M+ffn_down=q6_k.",
        "tune.matrix_choice": "The importance-matrix choice must be one of {known}.",
        "tune.no_type": "{type} is not a GGUF type this target builds; its types: {known}.",
        "tune.left_out": (
            "{type} is left out: the memory estimate says it does not fit the board ({need} of {ram} MB); name it to "
            "measure it anyway."),
        "tune.no_quantize_type": (
            "{type} is not a type this target's llama-quantize makes; per-tensor types need one of its quantized "
            "types: {known}."),
        "tune.too_many": "At most {most} candidates are measured in one run; left out: {dropped}.",
        "tune.nothing": (
            "No type to measure: none of the board's recommended types fits its memory. Name the types to measure "
            "(they are measured whatever the estimate says)."),
        "tune.chunks": "The chunks must be between {least} and {most} (default {default}).",
        "tune.context": "The context must be one of {known} (default {default}).",
        "tune.no_report": "{name} is not a tuning report of this framework.",
        "tune.no_choice": "The report recommends no type; name the one to build.",
        "tune.no_candidate": "{label} is not a candidate of this report.",
        "tune.gguf_only":
            "Auto-Tuning measures GGUF models (llama.cpp's KL divergence); RKLLM and RKNN are measured on the board.",
        "tune.size_unknown":
            "The model's size is not known before the download, so the disk need counts only the evaluation's logits.",
        "stopped.label": "the interrupted build {id} of the target {target}",
        "stopped.no_target": "unknown",
        "stopped.no_stage": "no stage",
        "stopped.stage": "{n} finished stage ({names})",
        "stopped.stages": "{n} finished stages ({names})",
        "stopped.stages_count": "{n} finished stages",
        "stopped.left": "what an interrupted build left: {done} and their intermediates",
        "stopped.cleanup_left": "the clean-up container could not make everything removable: {why}",
        "stopped.not_now": "{label} could not be continued now: {why}",
        "stopped.container": "The clean-up container ended with exit status {code}.",
        "stopped.no_audit": "The audit log is not available, so nothing was deleted.",
        "stopped.no_record": "The audit log cannot record the deletion; nothing was deleted.",
        "stopped.no_configuration": "The configuration of {label} is no longer readable.",
        "stopped.choice": "Unknown choice {choice}: continue or delete.",
        "stopped.unknown": "No interrupted build {id} is kept.",
        "stopped.needs_yes": "Deleting what it left needs your yes to its list first.",
    },
    "de": {
        "tune.tight": "knapp für den Speicher des Boards",
        "tune.too_big_yours": "passt nicht in den Speicher des Boards (deine Wahl)",
        "tune.unknown": "Speicherschätzung unbekannt ({why})",
        "tune.no_numbers": "Speicher des Boards oder Größe des Modells unbekannt",
        "tune.per_tensor": "Typen pro Tensor {types}",
        "tune.f16_unknown":
            "das F16-Modell (der Speicher dieses Computers oder die Größe des Modells ist nicht bekannt)",
        "tune.f16": "das F16-Modell",
        "tune.q8":
            "ein Q8_0 aus dem F16, dessen {size} GB nicht in drei Viertel der {memory} GB dieses Computers passen",
        "tune.noted": "{label} ({note})",
        "tune.candidates": "Kandidaten: {names}",
        "tune.reference": "Referenz: {what}",
        "tune.evaluation":
            "Auswertung: {chunks} Abschnitte zu {ctx} Tokens des festen Prüftexts (Englisch und Deutsch)",
        "tune.disk": "Festplatte auf einmal: etwa {size} GB",
        "tune.verdict.good": "gut",
        "tune.verdict.usable": "brauchbar",
        "tune.verdict.below_floor": "unter der Grenze",
        "tune.verdict.unknown": "unbekannt",
        "tune.none_measured": "Kein Kandidat ließ sich messen; der Bericht nennt zu jedem den Grund.",
        "tune.out.memory": "{label} passt nicht in den Speicher des Boards",
        "tune.out.quality": "{label} liegt unter der Qualitätsgrenze (KLD {kld} > {floor})",
        "tune.out.speed": "{label} schafft auf dem Board {speed} Tokens/s, weniger als {floor}",
        "tune.none_qualifies": "Kein Typ kommt infrage: {why}.",
        "tune.best_fits": (
            "{label}: die niedrigste KLD ({kld}, {verdict}) unter den gemessenen Typen, die infrage kommen; er passt "
            "auf das Board"),
        "tune.best_tight": (
            "{label}: die niedrigste KLD ({kld}, {verdict}) unter den gemessenen Typen, die infrage kommen; er ist "
            "knapp für das Board (nichts Gemessenes passt mit Reserve)"),
        "tune.larger": "{label} kam auf {kld}, innerhalb der Messunsicherheit, mit einer größeren Datei",
        "tune.speed": "auf dem Board {speed} Tokens/s gemessen",
        "tune.speed_unknown": "seine Geschwindigkeit auf dem Board ist noch nicht gemessen",
        "tune.sentence": "{text}.",
        "tune.memory.fits": "Speicher passt",
        "tune.memory.tight": "Speicher knapp",
        "tune.memory.does_not_fit": "Speicher reicht nicht",
        "tune.memory.unknown": "Speicher unbekannt",
        "tune.status.quantize_failed": "ließ sich nicht quantisieren",
        "tune.status.measure_failed": "ließ sich nicht messen",
        "tune.status.not_measured": "nicht gemessen (der Lauf hielt vorher an)",
        "tune.status.other": "nicht gemessen",
        "tune.row_failed": "{label}: {what}; {memory}",
        "tune.row": "{label}: {size}, {memory}, KLD {kld} ± {unc} ({verdict}), Top-1 {top1} %, {speed}",
        "tune.row_speed": "{speed} Tokens/s auf dem Board",
        "tune.row_no_speed": "Geschwindigkeit auf dem Board nicht gemessen",
        "tune.report": "Auto-Tuning von {model} für {board}",
        "tune.report_reference": "Referenz: {what}; {chunks} Abschnitte zu {ctx} Tokens des festen Prüftexts",
        "tune.report_row": "  {row}",
        "tune.recommended": "Empfohlen: {why}",
        "tune.no_recommendation": "Keine Empfehlung: {why}",
        "tune.best_measured": "Der beste gemessene Typ ist {label}.",
        "tune.how_speed": (
            "Geschwindigkeit: Baue einen Typ und lass den Board-Benchmark damit laufen; danach zeigt dieser Bericht "
            "die gemessenen Tokens/s."),
        "tune.note": "Hinweis: {text}",
        "tune.no_recipe": (
            "„{text}“ ist kein Kandidat mit Typen pro Tensor: Schreib TYP+MUSTER=TYP[,MUSTER=TYP], z. B. "
            "Q4_K_M+ffn_down=q6_k."),
        "tune.matrix_choice": "Die Wahl der Importance-Matrix muss eine von {known} sein.",
        "tune.no_type": "{type} ist kein GGUF-Typ, den dieses Target baut; seine Typen: {known}.",
        "tune.left_out": (
            "{type} bleibt weg: Laut Speicherschätzung passt er nicht auf das Board ({need} von {ram} MB); nenne "
            "ihn, um ihn trotzdem zu messen."),
        "tune.no_quantize_type": (
            "{type} ist kein Typ, den llama-quantize dieses Targets erzeugt; Typen pro Tensor brauchen einen seiner "
            "quantisierten Typen: {known}."),
        "tune.too_many": "In einem Lauf werden höchstens {most} Kandidaten gemessen; weggelassen: {dropped}.",
        "tune.nothing": (
            "Kein Typ zum Messen: Keiner der empfohlenen Typen des Boards passt in seinen Speicher. Nenne die Typen, "
            "die gemessen werden sollen (sie werden unabhängig von der Schätzung gemessen)."),
        "tune.chunks": "Es müssen {least} bis {most} Abschnitte sein (Standard {default}).",
        "tune.context": "Der Kontext muss einer von {known} sein (Standard {default}).",
        "tune.no_report": "{name} ist kein Tuning-Bericht dieses Frameworks.",
        "tune.no_choice": "Der Bericht empfiehlt keinen Typ; nenne den, der gebaut werden soll.",
        "tune.no_candidate": "{label} ist kein Kandidat dieses Berichts.",
        "tune.gguf_only": (
            "Auto-Tuning misst GGUF-Modelle (KL-Divergenz von llama.cpp); RKLLM und RKNN werden auf dem Board "
            "gemessen."),
        "tune.size_unknown": (
            "Die Größe des Modells ist vor dem Download nicht bekannt, deshalb zählt der Platzbedarf nur die Logits "
            "der Auswertung."),
        "stopped.label": "der unterbrochene Build {id} des Targets {target}",
        "stopped.no_target": "unbekannt",
        "stopped.no_stage": "keiner Stufe",
        "stopped.stage": "{n} fertigen Stufe ({names})",
        "stopped.stages": "{n} fertigen Stufen ({names})",
        "stopped.stages_count": "{n} fertigen Stufen",
        "stopped.left": "was ein unterbrochener Build übrig ließ, mit {done} und ihren Zwischendateien",
        "stopped.cleanup_left": "der Aufräum-Container konnte nicht alles löschbar machen: {why}",
        "stopped.not_now": "{label} ließ sich jetzt nicht fortsetzen: {why}",
        "stopped.container": "Der Aufräum-Container endete mit dem Status {code}.",
        "stopped.no_audit": "Das Audit-Log ist nicht verfügbar, deshalb wurde nichts gelöscht.",
        "stopped.no_record": "Das Audit-Log kann das Löschen nicht aufzeichnen; nichts wurde gelöscht.",
        "stopped.no_configuration": "Die Konfiguration ist nicht mehr lesbar: {label}.",
        "stopped.choice": "Die Wahl {choice} gibt es nicht: continue oder delete.",
        "stopped.unknown": "Kein unterbrochener Build {id} ist aufgehoben.",
        "stopped.needs_yes": "Zu löschen, was er übrig ließ, braucht erst dein Ja zu seiner Liste.",
    },
}
