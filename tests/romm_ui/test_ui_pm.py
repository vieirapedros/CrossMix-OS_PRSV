#!/usr/bin/env python3
# Testes da interface PortMaster do RomM Library (sem SDL: so logica e desenho com PIL).
# Uso: python3 tests/romm_ui/test_ui_pm.py   (sai com 1 se algo falhar)
import os
import sys
import tempfile

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "Apps", "RomMLibrary", "lib"))
import ui_pm  # noqa: E402

FONT = os.path.join(ROOT, "Apps", "PortMaster", "PortMaster", "themes", "hiviz", "Inter-Medium.otf")
OUT = os.path.join(tempfile.gettempdir(), "romm_ui_frames")
os.makedirs(OUT, exist_ok=True)
FAILS = []


def check(name, cond, detail=""):
    if cond:
        print("ok   - " + name)
    else:
        print("FAIL - " + name + (" (" + detail + ")" if detail else ""))
        FAILS.append(name)


# ---- ListView
lv = ui_pm.ListView(20, sel=0, rows=5)
check("lista começa no topo", lv.top == 0 and lv.sel == 0)
lv.move(-1)
check("não passa do início", lv.sel == 0)
lv.move(7)
check("move desce", lv.sel == 7)
check("janela segue a seleção", lv.top == 3 and list(lv.visible()) == [3, 4, 5, 6, 7], str(list(lv.visible())))
lv.page(1)
check("página para baixo", lv.sel == 12 and lv.top == 8)
lv.move(100)
check("não passa do fim", lv.sel == 19 and lv.top == 15)
lv.page(-1)
check("página para cima", lv.sel == 14)
empty = ui_pm.ListView(0)
empty.move(1)
check("lista vazia não quebra", empty.sel == 0 and list(empty.visible()) == [])
kept = ui_pm.ListView(20, sel=4, rows=9, top=5)
check("subir na lista rola uma linha, sem pular", kept.top == 4 and 4 in kept.visible(), str(kept.top))
kept2 = ui_pm.ListView(20, sel=9, rows=9, top=1)
check("descer dentro da janela não muda a rolagem", kept2.top == 1)
short = ui_pm.ListView(3, sel=9, rows=9)
check("seleção inicial fora do limite é corrigida", short.sel == 2 and short.top == 0)

# ---- texto
measure = lambda t: len(t) * 10  # noqa: E731
check("fit_text não mexe em texto curto", ui_pm.fit_text("abc", measure, 100) == "abc")
cut = ui_pm.fit_text("Pokémon Emerald Version", measure, 120)
check("fit_text corta com reticências", cut.endswith("…") and measure(cut) <= 120, repr(cut))
check("wrap_words quebra por palavra", ui_pm.wrap_words("um dois três quatro", measure, 90) ==
      ["um dois", "três", "quatro"], str(ui_pm.wrap_words("um dois três quatro", measure, 90)))

# ---- lista ou aviso
check("título curto com opções vira lista", not ui_pm.is_dialog("RomM Library", 14))
check("aviso longo com 1 opção vira diálogo", ui_pm.is_dialog("Tem certeza que quer apagar este jogo do cartão?", 2))
check("título com quebra de linha vira diálogo", ui_pm.is_dialog("Linha 1\nLinha 2", 1))
check("muitas opções ficam em lista mesmo com título longo",
      not ui_pm.is_dialog("Um título bem grande que passa de quarenta e oito caracteres", 9))

# ---- desenho real (fonte do PortMaster)
if not os.path.isfile(FONT):
    check("fonte do PortMaster presente", False, FONT)
else:
    items = ["Game Boy Advance", "Super Nintendo", "Mega Drive", "PlayStation", "Nintendo DS",
             "Dreamcast", "PSP", "Arcade (MAME)", "Neo Geo Pocket Color", "Game Boy Color"]
    img, view = ui_pm.draw_frame("RomM Library", items, 2, 1280, 720, FONT)
    img.convert("RGB").save(os.path.join(OUT, "list_1280.png"))
    check("lista 1280x720 tem o tamanho certo", img.size == (1280, 720), str(img.size))
    check("lista mostra seleção dentro da janela", view.sel == 2 and 2 in view.visible())
    img2, _ = ui_pm.draw_frame("RomM Library", items, 9, 1024, 768, FONT)
    img2.convert("RGB").save(os.path.join(OUT, "list_1024.png"))
    check("tela menor (Brick, 1024x768) desenha sem erro", img2.size == (1024, 768))
    dlg, dview = ui_pm.draw_frame("Deletar este jogo do cartão?\nAs saves e os states NÃO são apagados.",
                                  ["1. Não", "2. Sim"], 0, 1280, 720, FONT)
    dlg.convert("RGB").save(os.path.join(OUT, "dialog_1280.png"))
    check("diálogo desenha com 2 opções", dlg.size == (1280, 720) and dview.count == 2)
    long_title = "Um nome de jogo extremamente longo que não cabe na barra de título de jeito nenhum " * 2
    lt, _ = ui_pm.draw_frame(long_title, items, 0, 1280, 720, FONT)
    lt.convert("RGB").save(os.path.join(OUT, "list_long_title.png"))
    check("título longo na lista não estoura a tela", lt.size == (1280, 720))

# ---- procura a libSDL2 (PySDL2 precisa de UM diretorio)
import tempfile as _tf
_d1, _d2 = _tf.mkdtemp(), _tf.mkdtemp()
open(os.path.join(_d2, "libSDL2-2.0.so.0"), "w").close()
check("acha a SDL2 no segundo diretorio", ui_pm.find_sdl_dir([_d1, _d2]) == _d2)
check("sem SDL2 devolve None", ui_pm.find_sdl_dir([_d1]) is None)

# ---- erros que devem cair no selector (código 1), sem abrir janela
rc = ui_pm.main(["--title-file", "/nonexistent", "--items-file", "/nonexistent", "--font", FONT])
check("arquivo faltando devolve erro (1)", rc == ui_pm.EXIT_ERROR, str(rc))
rc = ui_pm.main(["--title-file", __file__, "--items-file", __file__, "--font", "/nonexistent.otf"])
check("fonte faltando devolve erro (1)", rc == ui_pm.EXIT_ERROR, str(rc))


# regressao: o indice 2 (terceiro item) nao pode ser confundido com "voltar"
import io as _io, contextlib as _cl
_orig_run = ui_pm.run_window
_tf = os.path.join(_d1, "t.txt"); _if = os.path.join(_d1, "i.txt")
open(_tf, "w", encoding="utf-8").write("T")
open(_if, "w", encoding="utf-8").write("a\nb\nc\nd\n")
for _ret, _want_rc, _want_out in ((2, 0, "2\n"), (ui_pm.BACK, ui_pm.EXIT_BACK, ""), (0, 0, "0\n")):
    ui_pm.run_window = lambda *a, _r=_ret, **k: _r
    _buf = _io.StringIO()
    with _cl.redirect_stdout(_buf):
        _rc = ui_pm.main(["--title-file", _tf, "--items-file", _if, "--font", FONT])
    check("indice %r: rc=%r saida=%r" % (_ret, _want_rc, _want_out),
          _rc == _want_rc and _buf.getvalue() == _want_out, "%r %r" % (_rc, _buf.getvalue()))
ui_pm.run_window = _orig_run

print("frames em " + OUT)
if FAILS:
    print("%d falha(s)" % len(FAILS))
    sys.exit(1)
print("todos os testes de ui_pm passaram")
