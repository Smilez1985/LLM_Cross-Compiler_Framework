#!/usr/bin/env bash
# uninstall.sh - LLM Cross-Compiler Framework: der Uninstaller für Linux.
#
# Das Gegenstück zu scripts/Uninstall-LLM-Cross-Compiler-Framework.bat. Er zeigt, was da ist, und fragt, bevor er etwas
# entfernt; ohne Eingabe bleibt alles. In dieser Reihenfolge:
#   1. Die Installation in /opt/llm-cross-compiler-framework mit allem darin, dem Starter /usr/local/bin/llm-framework
#      und deinem Eintrag im Anwendungsmenü. Liegt darin etwas, das nicht vom Installer ist, wählst du: sichern,
#      behalten, alles entfernen oder abbrechen. Bleibt sie, bleibt auch alles, was zu ihr gehört.
#   2. Nur nach diesem Ja, was der Installer sonst installiert hat (install-manifest.json): den Dienst llmcf-store
#      entfernt er immer, das Konto llmcf nach einem eigenen Ja, jedes Paket einzeln, mit einer Warnung und Nein als
#      Vorgabe. Was nicht aufgeschrieben ist, war vorher da und wird nie entfernt. Ein Paket geht nur, wenn kein anderes
#      es braucht (dpkg -r, rpm -e, pacman -R lehnen sonst ab); was als Abhängigkeit mitkam, bleibt.
#   3. Eine Installation unter dem früheren Namen (/opt/llm-conversion-framework), mit einer eigenen Frage.
#   4. Dein Ordner ~/.llm-framework (Einstellungen, Zugangsdaten, Builds, Modelle), mit einer eigenen Frage: behalten,
#      beiseitelegen oder entfernen; auch wenn die Installation bleibt. Den einer anderen Person bietet er nie an.
#   5. Die Gruppe llmcf, wenn die Installation weg ist und niemand mehr darin ist.
# Immer bleiben die Daten in /var/lib/llmcf. Die Fragen stellt orchestrator/Core/uninstall_installation.py.
#
# Aufruf: sudo ./scripts/uninstall.sh [--dry-run]     (--dry-run zeigt nur, wonach gefragt würde; ohne Root-Rechte möglich)

set -u

INSTALL_DIR="/opt/llm-cross-compiler-framework"
REPO_ROOT="$(dirname "$(dirname "$(realpath "${BASH_SOURCE[0]}")")")"
OLD_INSTALL_DIR="/opt/llm-conversion-framework"
LAUNCHER="/usr/local/bin/llm-framework"
SHARED_GROUP="llmcf"
# install.sh nimmt den zweiten Namen, wenn $SHARED_GROUP die eigene Gruppe einer Person ist.
SHARED_GROUP_ELSE="llmccf"
# Der Kommentar, mit dem install.sh sein eigenes Konto llmcf kennzeichnet; ein anderes gehört jemandem.
STORE_ACCOUNT_COMMENT="llmcf store service"
STORE_DATA="/var/lib/llmcf"
MODULE="orchestrator.Core.uninstall_installation"
DRY_RUN=0

is_root() { [ "$(id -u)" = "0" ]; }

# Das Python und der Ordner mit dem Code, mit dem die Fragen laufen: das Python der Installation und ihr Code, sonst das
# System-Python und der Quellordner (der Code dafür braucht nur die Standardbibliothek).
find_tools() {
    PYTHON_BIN=""
    CODE_DIR=""
    if [ -f "$INSTALL_DIR/orchestrator/Core/uninstall_installation.py" ]; then
        CODE_DIR="$INSTALL_DIR"
    elif [ -f "$REPO_ROOT/orchestrator/Core/uninstall_installation.py" ]; then
        CODE_DIR="$REPO_ROOT"
    fi
    if [ -x "$INSTALL_DIR/.venv/bin/python" ]; then
        PYTHON_BIN="$INSTALL_DIR/.venv/bin/python"
    else
        PYTHON_BIN="$(command -v python3 2> /dev/null || true)"
    fi
    [ -n "$PYTHON_BIN" ] && [ -n "$CODE_DIR" ]
}

# Die Person, für die gefragt wird: wer sudo aufgerufen hat. Ihr Home kommt aus der Benutzerdatenbank, nie aus $HOME
# (das ist unter sudo oft das von root). Ohne sudo ist es, wer das Skript aufruft (--dry-run), nie root.
person_name() {
    local user="${SUDO_USER:-}"
    if [ -z "$user" ]; then user="$(id -un)"; fi
    [ "$user" != "root" ] || return 1
    echo "$user"
}

# Die Gruppe dieser Installation, abgelesen an ihrem Ordner.
installation_group() {
    if [ "$(stat -c %G -- "$INSTALL_DIR" 2> /dev/null)" = "$SHARED_GROUP_ELSE" ]; then
        echo "$SHARED_GROUP_ELSE"
    else
        echo "$SHARED_GROUP"
    fi
}

closing_note() {
    local account
    echo
    for account in llmcf llmccf; do
        if [ "$(getent passwd "$account" 2> /dev/null | cut -d: -f5 | cut -d, -f1)" = "$STORE_ACCOUNT_COMMENT" ]; then
            echo "Nicht entfernt: das Konto $account (ein neuer Lauf von install.sh nutzt es wieder;"
            echo "von Hand: sudo userdel $account)."
        fi
    done
    if [ -d "$STORE_DATA" ]; then
        echo "Nicht entfernt: $STORE_DATA (die Wissensbasis, Dittos Archiv, der Tresor und die Aufzeichnungen jeder"
        echo "Person, soweit sie im Dienst liegen); ein neuer Lauf von install.sh nutzt die Daten wieder. Erst sichern,"
        echo "wenn sie noch gebraucht werden, dann von Hand entfernen."
    fi
    echo "Ebenso bleiben: Images und Container in der Container-Engine, Ordner, die du in den Einstellungen selbst"
    echo "gewählt hast, der Schlüssel eines Tresors im Schlüsselbund und Einträge für llmcf in KI-Apps (MCP) und"
    echo "Editoren."
    echo "Pakete, die nur als Abhängigkeit mitkamen, bleiben. Was die Paketverwaltung davon nicht mehr braucht, zeigt sie"
    echo "selbst, bevor sie es entfernt (zum Beispiel: sudo apt autoremove)."
}

main() {
    local arg person args=()
    for arg in "$@"; do
        case "$arg" in
            --dry-run) DRY_RUN=1 ;;
            -h|--help) sed -n '2,20p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'; return 0 ;;
            *) echo "Unbekannte Option: $arg (erlaubt: --dry-run)"; return 2 ;;
        esac
    done
    if [ "$DRY_RUN" != "1" ] && ! is_root; then
        echo "Dieses Skript entfernt die Installation und Pakete: Starte es mit sudo (sudo ./scripts/uninstall.sh)."
        echo "Ohne Root-Rechte zeigt '--dry-run', wonach gefragt würde."
        return 1
    fi
    if ! find_tools; then
        echo "Es gibt hier weder eine Installation unter $INSTALL_DIR noch den Quellordner mit dem Uninstaller-Code und ein"
        echo "Python (python3); es scheint nichts installiert zu sein."
        return 1
    fi
    args=(--install-dir "$INSTALL_DIR" --old-dir "$OLD_INSTALL_DIR" --launcher "$LAUNCHER"
          --group "$(installation_group)" --data-dir "$STORE_DATA")
    if person="$(person_name)"; then
        args+=(--user "$person")
    else
        echo "Hinweis: Als root ohne sudo wird nach keinem persönlichen Ordner und Menüeintrag gefragt."
    fi
    if [ "$DRY_RUN" = "1" ]; then args+=(--dry-run); fi
    # Aus dem Ordner des Codes gestartet: 'python -m' sucht Module zuerst im aktuellen Ordner.
    (cd "$CODE_DIR" && PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$CODE_DIR" "$PYTHON_BIN" -m "$MODULE" "${args[@]}")
    local rc=$?
    # Der Schlusshinweis nur nach einem Lauf, der durchging: Nach einem Fehler steht dessen Meldung zuletzt da.
    if [ "$rc" -eq 0 ]; then closing_note; fi
    return "$rc"
}

# Tests laden das Skript mit 'source', um einzelne Funktionen zu prüfen; nur ein direkter Aufruf entfernt.
if [[ "${BASH_SOURCE[0]}" == "${0}" ]]; then
    main "$@"
fi
