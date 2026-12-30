#!/usr/bin/env python3
"""
The expert of Ditto's archive in English and German: its check, the plan of a call, its verdict, what it costs
(llm/model_prices.py) and the model ranking (Core/model_ranking.py); sentences of utils/said.py, so the commands read
English and a window its own language.
"""

TEXTS = {
    "en": {
        "price.said.line": "Price: ${input} input and ${output} output per million tokens ({source}{checked}){search}",
        "price.said.checked": ", checked {day}",
        "price.said.per_search": "; ${price} per web search",
        "price.said.until": "This price holds until {until}; it is ${input} input and ${output} output after that.",
        "price.said.long_unknown": "A long prompt is priced higher, and the page does not say from how many tokens on.",
        "price.said.openrouter": "OpenRouter's API, GET {url}",
        "price.said.reading": "Reading OpenRouter's prices",
        "price.said.none_before": "No price known for this model: the cost cannot be estimated before the call.",
        "price.said.none_after": "No price known for this model: the cost of the call is not known.",
        "price.said.estimate": (
            "Estimated cost: at most ${dollars} ({prompt} prompt tokens at ${input}, up to {limit} output tokens "
            "at ${output} per million{searches})."),
        "price.said.up_to_searches": ", up to {count} web searches at ${price} each",
        "price.said.searches_no_price": "Plus up to {count} web searches, whose price is not known.",
        "price.said.searches_open":
            "Plus ${price} per web search; how many searches the expert makes is not known before.",
        "price.said.searches_open_no_price":
            "Plus its web searches, whose price is not known; how many it makes is not known before.",
        "price.said.cost": "Cost: ${dollars} ({prompt} prompt tokens, {output} output tokens).",
        "price.said.cost_searches":
            "Cost: ${dollars} ({prompt} prompt tokens, {output} output tokens, {searches} web searches).",
        "price.said.cost_plus": "Plus {searches} web searches at a price that is not known.",
        "ranking.said.none": "No model ranking was fetched on this computer yet.",
        "ranking.said.no_date": "no date given",
        "ranking.said.no_time": "at an unknown time",
        "ranking.said.version": ", version {version}",
        "ranking.said.head": "{label} (as of {when}, fetched {fetched}{version}; {attribution}).",
        "ranking.said.summary": "{label}: {count} models, as of {when}, fetched {fetched}{version}.",
        "ranking.said.licence": "{attribution}. Licence: {licence}.",
        "ranking.said.ditto_listed": "Ditto's model {model}: place {place} of {count} as {name}, score {score}",
        "ranking.said.expert_listed": "The expert {model}: place {place} of {count} as {name}, score {score}",
        "ranking.said.ditto_unlisted": "Ditto's model {model}: not listed in this ranking",
        "ranking.said.expert_unlisted": "The expert {model}: not listed in this ranking",
        "ranking.said.same_model":
            "The expert is Ditto's own model; choose another model (another model of the same provider is fine).",
        "ranking.said.you_decide":
            "Without a ranking it is not known whether the expert is the stronger model: you decide.",
        "ranking.said.missing": (
            "{model} is not listed in this ranking (or not in the framework's table of its names): you decide "
            "whether the expert is the stronger model."),
        "ranking.said.missing_both": (
            "{model} and {other} are not listed in this ranking (or not in the framework's table of its names): "
            "you decide whether the expert is the stronger model."),
        "ranking.said.weaker": "The expert does not rank above Ditto's model: choose a stronger model.",
        "ranking.said.aa_no_json": "Artificial Analysis sent no JSON.",
        "ranking.said.aa_no_list": "Artificial Analysis' answer has no list of models.",
        "ranking.said.hf_no_json": "Hugging Face's rows API sent no JSON.",
        "ranking.said.epoch_no_index": "Epoch AI's benchmark data holds no readable Capabilities Index.",
        "ranking.said.epoch_no_columns": "Epoch AI's Capabilities Index has no columns Model and eci.",
        "ranking.said.unknown_source": "No model ranking named {source}; one of: {known}.",
        "ranking.said.fetching": "Fetching the {label}",
        "ranking.said.needs_key":
            "The {label} needs your own key from Artificial Analysis (stored as the secret {secret}).",
        "ranking.said.not_fetched": "The {label} could not be fetched: {reason}",
        "ranking.said.no_scores": "The {label} listed no model with a score.",
        "ranking.said.key_in_service": "The key is kept in the store service.",
        "expert.said.head": "The expert: {expert} (effort {effort}); Ditto's model: {ditto}.",
        "expert.said.nobody": "none",
        "expert.said.unknown": "unknown",
        "expert.said.search_provider": "Web search: the provider's own ({tool}, {source}, checked {checked})",
        "expert.said.search_elsewhere": (
            "Web search: the framework's own (the provider's {tool} is documented for another endpoint than the "
            "one the framework uses, checked {checked})"),
        "expert.said.search_none": "Web search: the framework's own (the provider has none through the framework)",
        "expert.said.price_openrouter": "Price: read from OpenRouter's own API before each call.",
        "expert.said.price_none": "Price: no price known for this model (the cost cannot be estimated).",
        "expert.said.not_set": "No expert is set (archive_expert).",
        "expert.said.effort": "The effort {effort} is none of {known}.",
        "expert.said.form": "The expert is written as provider:model, for example anthropic:claude-opus-5-5.",
        "expert.said.ditto_not_set":
            "Ditto's model is not set up, so it is not known whether the expert is the stronger model: you decide.",
        "expert.said.not_usable": "This model cannot be the expert.",
        "expert.said.not_accepted": "{setting} cannot be {value}.",
        "expert.said.provider": "The provider {provider} is not in the catalogue ({known}).",
        "expert.said.balance_unread": "The balance of the expert's account was not read.",
        "expert.said.plan_head": "The expert {expert} (effort {effort}) is asked about the archive entry {entry}.",
        "expert.said.leaves": "What leaves this computer (after the privacy filter):",
        "expert.said.plan_provider":
            "Web search: the provider's own ({tool}), at most {count} searches, billed by the provider per search.",
        "expert.said.plan_framework": (
            "Web search: the framework's own, at most {count} searches, under the tool permissions of the "
            "archive's expert."),
        "expert.said.plan_none": (
            "Web search: none (the web search is off and the provider has none here): the expert answers from its "
            "knowledge alone."),
        "expert.said.consent": "Asking the expert needs your yes to ask without a confirmed balance.",
        "expert.said.no_verdict": "The expert gave no verdict{stop}.",
        "expert.said.verdict_searched": "Verdict: {verdict} ({count} searches)",
        "expert.said.verdict_knowledge": "Verdict: {verdict} (from its knowledge alone: it did not search)",
        "expert.said.verdict.usable": "usable",
        "expert.said.verdict.doubtful": "doubtful",
        "expert.said.verdict.made_up": "made_up",
        "expert.said.reasons": "Reasons:",
        "expert.said.agrees": "Agrees:",
        "expert.said.differs": "Differs:",
        "expert.said.new_sources": "New sources:",
        "expert.said.dropped": "Dropped (no search of this call returned them):",
        "expert.said.corrected": "Corrected value: {value}{sentence}",
        "expert.said.search_off": "the framework's web search is off (no way is set)",
        "expert.said.search_denied": (
            "the tool permissions of the archive's expert deny web_search (Tool Permissions, whose: the expert of "
            "Ditto's archive)"),
        "expert.said.no_ditto": "Ditto is not available, so the expert cannot be asked.",
        "expert.said.output_range": "The output limit is {low} to {high} tokens, not {value}.",
        "expert.said.ask_nobody": "No expert can be asked: set one first.",
        "expert.said.search_range": "The most searches for this call are 1 to {high}, not {value}.",
        "expert.said.pages_cost": (
            "The pages the provider's search reads count as input tokens at the model's price; the estimate cannot "
            "know them before."),
        "expert.said.framework_asks": (
            "The framework's web search runs under the tool permissions of the archive's expert; where they ask, "
            "each search is its own question to you before it runs."),
        "expert.said.no_search": "No web search: {reason}.",
        "expert.said.needs_yes": "{balance} Asking needs your yes to ask without a confirmed balance.",
        "expert.said.knowledge_only": "The expert had no web search: its verdict rests on its knowledge alone.",
        "expert.said.not_taken":
            "{count} source(s) the verdict names came back from no search of this call and are not taken.",
        "expert.said.nothing_to_accept": "There is no verdict to accept.",
        "expert.said.no_corrected": "The expert gave no corrected value.",
    },
    "de": {
        "price.said.line": (
            "Preis: {input} $ für die Eingabe und {output} $ für die Ausgabe je Million Token "
            "({source}{checked}){search}"),
        "price.said.checked": ", geprüft am {day}",
        "price.said.per_search": "; {price} $ je Websuche",
        "price.said.until": (
            "Dieser Preis gilt bis {until}; danach sind es {input} $ für die Eingabe und {output} $ für die "
            "Ausgabe."),
        "price.said.long_unknown": "Ein langer Prompt kostet mehr, und die Seite sagt nicht, ab wie vielen Token.",
        "price.said.openrouter": "OpenRouters API, GET {url}",
        "price.said.reading": "Das Lesen der Preise von OpenRouter",
        "price.said.none_before":
            "Für dieses Modell ist kein Preis bekannt: Die Kosten lassen sich vor dem Aufruf nicht schätzen.",
        "price.said.none_after": "Für dieses Modell ist kein Preis bekannt: Die Kosten des Aufrufs sind nicht bekannt.",
        "price.said.estimate": (
            "Geschätzte Kosten: höchstens {dollars} $ ({prompt} Prompt-Token zu {input} $, bis zu {limit} "
            "Ausgabe-Token zu {output} $ je Million{searches})."),
        "price.said.up_to_searches": ", bis zu {count} Websuchen zu je {price} $",
        "price.said.searches_no_price": "Dazu kommen bis zu {count} Websuchen, deren Preis nicht bekannt ist.",
        "price.said.searches_open":
            "Dazu kommen {price} $ je Websuche; wie viele Suchen der Experte macht, ist vorher nicht bekannt.",
        "price.said.searches_open_no_price": (
            "Dazu kommen seine Websuchen, deren Preis nicht bekannt ist; wie viele es werden, ist vorher nicht "
            "bekannt."),
        "price.said.cost": "Kosten: {dollars} $ ({prompt} Prompt-Token, {output} Ausgabe-Token).",
        "price.said.cost_searches":
            "Kosten: {dollars} $ ({prompt} Prompt-Token, {output} Ausgabe-Token, {searches} Websuchen).",
        "price.said.cost_plus": "Dazu kommen {searches} Websuchen, deren Preis nicht bekannt ist.",
        "ranking.said.none": "Auf diesem Computer wurde noch keine Modell-Rangliste geholt.",
        "ranking.said.no_date": "kein Datum angegeben",
        "ranking.said.no_time": "zu unbekannter Zeit",
        "ranking.said.version": ", Version {version}",
        "ranking.said.head": "{label} (Stand {when}, geholt {fetched}{version}; {attribution}).",
        "ranking.said.summary": "{label}: {count} Modelle, Stand {when}, geholt {fetched}{version}.",
        "ranking.said.licence": "{attribution}. Lizenz: {licence}.",
        "ranking.said.ditto_listed": "Dittos Modell {model}: Platz {place} von {count} als {name}, Wertung {score}",
        "ranking.said.expert_listed": "Der Experte {model}: Platz {place} von {count} als {name}, Wertung {score}",
        "ranking.said.ditto_unlisted": "Dittos Modell {model}: nicht in dieser Rangliste",
        "ranking.said.expert_unlisted": "Der Experte {model}: nicht in dieser Rangliste",
        "ranking.said.same_model": (
            "Der Experte ist Dittos eigenes Modell; nötig ist ein anderes Modell (auch ein anderes desselben "
            "Anbieters geht)."),
        "ranking.said.you_decide": (
            "Ohne Rangliste ist nicht bekannt, ob der Experte das stärkere Modell ist: Das bleibt der eigenen "
            "Einschätzung überlassen."),
        "ranking.said.missing": (
            "{model} steht nicht in dieser Rangliste (oder nicht in der Namenstabelle des Frameworks): Ob der "
            "Experte das stärkere Modell ist, bleibt der eigenen Einschätzung überlassen."),
        "ranking.said.missing_both": (
            "{model} und {other} stehen nicht in dieser Rangliste (oder nicht in der Namenstabelle des "
            "Frameworks): Ob der Experte das stärkere Modell ist, bleibt der eigenen Einschätzung überlassen."),
        "ranking.said.weaker": "Der Experte steht nicht über Dittos Modell: Nötig ist ein stärkeres Modell.",
        "ranking.said.aa_no_json": "Artificial Analysis hat kein JSON geschickt.",
        "ranking.said.aa_no_list": "Die Antwort von Artificial Analysis enthält keine Liste von Modellen.",
        "ranking.said.hf_no_json": "Die Zeilen-API von Hugging Face hat kein JSON geschickt.",
        "ranking.said.epoch_no_index": "Die Benchmark-Daten von Epoch AI enthalten keinen lesbaren Capabilities Index.",
        "ranking.said.epoch_no_columns": "Der Capabilities Index von Epoch AI hat keine Spalten Model und eci.",
        "ranking.said.unknown_source": "Eine Modell-Rangliste {source} gibt es nicht; möglich sind: {known}.",
        "ranking.said.fetching": "Das Holen von {label}",
        "ranking.said.needs_key":
            "{label} braucht einen eigenen Schlüssel von Artificial Analysis (gespeichert als Geheimnis {secret}).",
        "ranking.said.not_fetched": "{label} konnte nicht geholt werden: {reason}",
        "ranking.said.no_scores": "{label} nannte kein Modell mit einer Wertung.",
        "ranking.said.key_in_service": "Der Schlüssel liegt im Speicherdienst.",
        "expert.said.head": "Der Experte: {expert} (Aufwand {effort}); Dittos Modell: {ditto}.",
        "expert.said.nobody": "keiner",
        "expert.said.unknown": "unbekannt",
        "expert.said.search_provider": "Websuche: die eigene des Anbieters ({tool}, {source}, geprüft am {checked})",
        "expert.said.search_elsewhere": (
            "Websuche: die des Frameworks ({tool} des Anbieters ist für einen anderen Endpunkt dokumentiert als "
            "den, den das Framework nutzt; geprüft am {checked})"),
        "expert.said.search_none": "Websuche: die des Frameworks (vom Anbieter gibt es über das Framework keine)",
        "expert.said.price_openrouter": "Preis: wird vor jedem Aufruf aus OpenRouters eigener API gelesen.",
        "expert.said.price_none":
            "Preis: Für dieses Modell ist keiner bekannt (die Kosten lassen sich nicht schätzen).",
        "expert.said.not_set": "Es ist kein Experte gesetzt (archive_expert).",
        "expert.said.effort": "Den Aufwand {effort} gibt es nicht; möglich sind: {known}.",
        "expert.said.form": "Der Experte wird als Anbieter:Modell geschrieben, zum Beispiel anthropic:claude-opus-5-5.",
        "expert.said.ditto_not_set": (
            "Dittos Modell ist nicht eingerichtet, deshalb ist nicht bekannt, ob der Experte das stärkere Modell "
            "ist: Das bleibt der eigenen Einschätzung überlassen."),
        "expert.said.not_usable": "Dieses Modell kann nicht der Experte sein.",
        "expert.said.not_accepted": "{setting} kann nicht {value} sein.",
        "expert.said.provider": "Den Anbieter {provider} gibt es im Katalog nicht ({known}).",
        "expert.said.balance_unread": "Das Guthaben des Kontos des Experten wurde nicht gelesen.",
        "expert.said.plan_head": "Der Experte {expert} (Aufwand {effort}) wird zum Archiv-Eintrag {entry} gefragt.",
        "expert.said.leaves": "Das verlässt diesen Computer (nach dem Datenschutzfilter):",
        "expert.said.plan_provider": (
            "Websuche: die eigene des Anbieters ({tool}), höchstens {count} Suchen, die der Anbieter je Suche "
            "abrechnet."),
        "expert.said.plan_framework": (
            "Websuche: die des Frameworks, höchstens {count} Suchen, unter den Tool-Berechtigungen des "
            "Archiv-Experten."),
        "expert.said.plan_none": (
            "Websuche: keine (die Websuche ist aus, und der Anbieter hat hier keine): Der Experte antwortet nur "
            "aus seinem Wissen."),
        "expert.said.consent": "Den Experten ohne bestätigtes Guthaben zu fragen braucht ein ausdrückliches Ja.",
        "expert.said.no_verdict": "Der Experte hat kein Urteil abgegeben{stop}.",
        "expert.said.verdict_searched": "Urteil: {verdict} ({count} Suchen)",
        "expert.said.verdict_knowledge": "Urteil: {verdict} (nur aus seinem Wissen: ohne Suche)",
        "expert.said.verdict.usable": "brauchbar",
        "expert.said.verdict.doubtful": "zweifelhaft",
        "expert.said.verdict.made_up": "erfunden",
        "expert.said.reasons": "Gründe:",
        "expert.said.agrees": "Stimmt überein:",
        "expert.said.differs": "Weicht ab:",
        "expert.said.new_sources": "Neue Quellen:",
        "expert.said.dropped": "Verworfen (keine Suche dieses Aufrufs hat sie geliefert):",
        "expert.said.corrected": "Korrigierter Wert: {value}{sentence}",
        "expert.said.search_off": "die Websuche des Frameworks ist aus (kein Weg gesetzt)",
        "expert.said.search_denied": (
            "die Tool-Berechtigungen des Archiv-Experten verbieten web_search (Tool-Berechtigungen, wessen: der "
            "Experte von Dittos Archiv)"),
        "expert.said.no_ditto": "Ditto ist nicht verfügbar, deshalb kann der Experte nicht gefragt werden.",
        "expert.said.output_range": "Die Ausgabegrenze liegt bei {low} bis {high} Token, nicht {value}.",
        "expert.said.ask_nobody": "Es ist kein Experte da, der gefragt werden kann: Zuerst ist einer zu setzen.",
        "expert.said.search_range": "Für diesen Aufruf sind 1 bis {high} Suchen möglich, nicht {value}.",
        "expert.said.pages_cost": (
            "Die Seiten, die die Suche des Anbieters liest, zählen als Eingabe-Token zum Preis des Modells; die "
            "Schätzung kann sie vorher nicht kennen."),
        "expert.said.framework_asks": (
            "Die Websuche des Frameworks läuft unter den Tool-Berechtigungen des Archiv-Experten; wo diese "
            "nachfragen, kommt vor jeder Suche eine eigene Frage."),
        "expert.said.no_search": "Keine Websuche: {reason}.",
        "expert.said.needs_yes": "{balance} Ohne bestätigtes Guthaben zu fragen braucht ein ausdrückliches Ja.",
        "expert.said.knowledge_only": "Der Experte hatte keine Websuche: Sein Urteil beruht nur auf seinem Wissen.",
        "expert.said.not_taken": (
            "{count} im Urteil genannte Quelle(n) hat keine Suche dieses Aufrufs geliefert; sie werden nicht "
            "übernommen."),
        "expert.said.nothing_to_accept": "Es gibt kein Urteil, das sich annehmen lässt.",
        "expert.said.no_corrected": "Der Experte hat keinen korrigierten Wert genannt.",
    },
}

__all__ = ["TEXTS"]
