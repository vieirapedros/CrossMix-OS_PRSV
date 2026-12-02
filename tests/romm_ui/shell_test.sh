#!/bin/sh
# Testa a escolha de interface em lib/common.sh (ui_choose): PortMaster (ui_pm.py) com fallback para o selector.
# Usa um python3.11 e um selector falsos; nao abre janela. Uso: sh tests/romm_ui/shell_test.sh

ROOT=$(cd "$(dirname "$0")/../.." && pwd)
T=$(mktemp -d /tmp/rommui_shell.XXXXXX)
trap 'rm -rf "$T"' EXIT
mkdir -p "$T/System/bin" "$T/Apps/PortMaster/PortMaster/themes/hiviz" "$T/Data/romm" "$T/System/logs"
ln -s "$ROOT/Apps/PortMaster/PortMaster/themes/hiviz/Inter-Medium.otf" "$T/Apps/PortMaster/PortMaster/themes/hiviz/Inter-Medium.otf"
# selector falso: sempre escolhe "c" (ultimo item)
cat >"$T/System/bin/selector" <<'EOF'
#!/bin/sh
echo "You selected: c"
EOF
chmod +x "$T/System/bin/selector"
FAILS=0
ok() { echo "ok   - $1"; }
bad() { echo "FAIL - $1 (obtido: [$2])"; FAILS=$((FAILS + 1)); }

run_case() { # nome, codigo-do-python-falso, saida-do-python-falso
  printf '#!/bin/sh\n%s\n' "$3" >"$T/System/bin/python3.11"
  chmod +x "$T/System/bin/python3.11"
  rm -f "$T/System/logs/romm_library.log"
  OUT=$(ROMM_SDCARD="$T" sh -c "
    . '$ROOT/Apps/RomMLibrary/lib/i18n.sh'
    APP_DIR='$ROOT/Apps/RomMLibrary'
    . '$ROOT/Apps/RomMLibrary/lib/common.sh'
    lang_load pt 2>/dev/null
    ui_choose 'Titulo' 'a' 'b' 'c'
  " 2>/dev/null)
  printf '%s' "$OUT"
}

# 1. python escolhe o indice 1 (item "b")
OUT=$(run_case pm-ok 0 'for last in "$@"; do :; done; printf 1 >"$last"; exit 0')
[ "$OUT" = "b" ] && ok "PortMaster devolve o item escolhido" || bad "PortMaster devolve o item escolhido" "$OUT"

# 2. python: B (codigo 2) -> cancelado, vazio, sem selector
OUT=$(run_case pm-back 2 'exit 2')
[ -z "$OUT" ] && ok "B no PortMaster cancela (vazio)" || bad "B no PortMaster cancela (vazio)" "$OUT"

# 3. python falha (codigo 1) -> cai para o selector ("c") e registra no log
OUT=$(run_case pm-fail 1 'echo erro >&2; exit 1')
[ "$OUT" = "c" ] && ok "falha do PortMaster cai para o selector" || bad "falha do PortMaster cai para o selector" "$OUT"
grep -q "ui_pm: falhou" "$T/System/logs/romm_library.log" 2>/dev/null && ok "falha fica no log" || bad "falha fica no log" "$(cat "$T/System/logs/romm_library.log" 2>/dev/null)"

# 4. cfg ui=classic nao chama o python
printf '{"ui":"classic"}' >"$T/Data/romm/config.json"
printf '#!/bin/sh\necho "NAO DEVIA RODAR"; exit 0\n' >"$T/System/bin/python3.11"
OUT=$(ROMM_SDCARD="$T" sh -c "
  . '$ROOT/Apps/RomMLibrary/lib/i18n.sh'
  APP_DIR='$ROOT/Apps/RomMLibrary'
  . '$ROOT/Apps/RomMLibrary/lib/common.sh'
  lang_load pt 2>/dev/null
  ui_choose 'Titulo' 'a' 'b' 'c'
" 2>/dev/null)
[ "$OUT" = "c" ] && ok "ui=classic usa o selector" || bad "ui=classic usa o selector" "$OUT"
rm -f "$T/Data/romm/config.json"

if [ "$FAILS" -gt 0 ]; then echo "$FAILS falha(s)"; exit 1; fi
echo "todos os testes de shell passaram"
