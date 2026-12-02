#!/bin/sh
# Testes da interface PortMaster do RomM Library: logica e desenho (python) + escolha/fallback (shell).
# Nao abre janela: a parte SDL so roda no aparelho. Uso: sh tests/romm_ui/run.sh
ROOT=$(cd "$(dirname "$0")/../.." && pwd)
cd "$ROOT" || exit 1
rc=0
python3 tests/romm_ui/test_ui_pm.py || rc=1
sh tests/romm_ui/shell_test.sh || rc=1
exit $rc
