#!/usr/bin/env python3.11
# RomM Library - interface no estilo PortMaster (lista e dialogo), em PySDL2 + PIL.
#
# Uso (chamado por lib/common.sh, funcao ui_choose):
#   ui_pm.py --title-file F --items-file F --font F [--sel N] [--lib DIR]
# Saida:
#   stdout: indice (0-based) do item escolhido
#   codigo 0: escolheu (A);  2: voltou (B);  1: erro (o shell cai para o selector classico)
#
# A logica (ListView) e o desenho (draw_frame) nao dependem do SDL: os testes em
# tests/romm_ui/ renderizam PNG com PIL.  So run_window() precisa de libSDL2.
import ctypes
import os
import sys
import time

# Layout de referencia (Smart Pro, 1280x720). Medidas sao escaladas pela tela real.
REF_W, REF_H = 1280, 720
HEADER_H, FOOTER_H = 96, 64
ROW_H, MARGIN_X = 62, 40
SIZE_TITLE, SIZE_ITEM, SIZE_SMALL = 44, 34, 28

HINT_LIST = "A  Abrir      B  Voltar      L/R  Página"
HINT_DIALOG = "A  Escolher      B  Voltar"

EXIT_OK, EXIT_ERROR, EXIT_BACK = 0, 1, 2
# sentinela interno de "voltar": nao pode colidir com um indice valido (0, 1, 2...)
BACK = -1


# ----------------------------------------------------------------- logica da lista (sem SDL)
class ListView:
    """Selecao e janela de rolagem de uma lista. rows = linhas visiveis."""

    def __init__(self, count, sel=0, rows=9, top=0):
        self.count = count
        self.rows = max(1, rows)
        self.sel = min(max(sel, 0), max(count - 1, 0))
        self.top = max(0, top)
        self._fit()

    def _fit(self):
        if self.sel < self.top:
            self.top = self.sel
        if self.sel >= self.top + self.rows:
            self.top = self.sel - self.rows + 1
        self.top = max(0, min(self.top, max(0, self.count - self.rows)))

    def move(self, delta):
        if self.count:
            self.sel = min(max(self.sel + delta, 0), self.count - 1)
            self._fit()

    def page(self, direction):
        self.move(direction * self.rows)

    def visible(self):
        return range(self.top, min(self.top + self.rows, self.count))


def wrap_words(text, measure, max_w):
    """Quebra um paragrafo por palavras. measure(str) -> largura em px."""
    lines, cur = [], ""
    for word in text.split():
        cand = word if not cur else cur + " " + word
        if measure(cand) <= max_w or not cur:
            cur = cand
        else:
            lines.append(cur)
            cur = word
    if cur or not lines:
        lines.append(cur)
    return lines


def fit_text(text, measure, max_w):
    """Corta o texto com reticencias ate caber em max_w px (nunca corta o fim sem avisar)."""
    if measure(text) <= max_w:
        return text
    lo, hi = 0, len(text)
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if measure(text[:mid] + "…") <= max_w:
            lo = mid
        else:
            hi = mid - 1
    return text[:lo] + "…"


def is_dialog(title, count):
    """Aviso ou confirmacao: texto longo ou em varias linhas, com poucas opcoes."""
    return count <= 4 and ("\n" in title or len(title) > 40)


# ----------------------------------------------------------------- desenho (PIL)
def _scale(w, h):
    return min(w / REF_W, h / REF_H)


def _fonts(font_path, s):
    from PIL import ImageFont

    def f(px):
        return ImageFont.truetype(font_path, max(10, int(round(px * s))))

    return f(SIZE_TITLE), f(SIZE_ITEM), f(SIZE_SMALL)


_BG_CACHE = {}


def _background(w, h):
    """Gradiente escuro liso (o fundo aprovado nas previas)."""
    from PIL import Image, ImageDraw

    key = (w, h)
    if key not in _BG_CACHE:
        top, bot = (26, 30, 44), (10, 11, 18)
        im = Image.new("RGB", (w, h))
        d = ImageDraw.Draw(im)
        for y in range(h):
            t = y / max(h - 1, 1)
            d.line([(0, y), (w, y)], fill=tuple(int(top[i] + (bot[i] - top[i]) * t) for i in range(3)))
        _BG_CACHE[key] = im
    return _BG_CACHE[key].copy()


def _highlight(img, box, radius, width, gold=(255, 205, 64)):
    """Destaque da linha selecionada: fundo dourado translucido + contorno, misturado sobre a imagem.
    (ImageDraw sobre RGBA substitui os pixels; sem a mistura o texto dourado some no destaque.)"""
    from PIL import Image, ImageDraw

    ov = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(ov).rounded_rectangle(box, radius=radius, fill=gold + (40,), outline=gold + (255,), width=width)
    return Image.alpha_composite(img, ov)


def draw_frame(title, items, sel, w, h, font_path, rows=None, top=0):
    """Monta a tela inteira como imagem RGBA (w x h). Devolve (imagem, ListView).
    top: primeira linha visivel (a rolagem segue a tela anterior, nao a selecao)."""
    from PIL import Image, ImageDraw

    s = _scale(w, h)
    f_title, f_item, f_small = _fonts(font_path, s)
    measure = lambda t, f=f_item: f.getlength(t)
    img = _background(w, h).convert("RGBA")
    d = ImageDraw.Draw(img)
    fill_bar = (10, 12, 18, 235)
    gold = (255, 205, 64)
    text = (245, 242, 230)
    dim = (170, 176, 192)
    px = lambda v: int(round(v * s))

    if is_dialog(title, len(items)):
        panel_w = min(w - px(160), px(900))
        lines = []
        for para in title.split("\n"):
            lines += wrap_words(para, lambda t: f_item.getlength(t), panel_w - px(80)) if para else [""]
        line_h = px(ROW_H) * 3 // 4
        panel_h = px(60) + len(lines) * line_h + len(items) * px(ROW_H) + px(40)
        top = max(px(40), (h - panel_h) // 2)
        x0 = (w - panel_w) // 2
        d.rounded_rectangle([x0, top, x0 + panel_w, top + panel_h], radius=px(18),
                            fill=(18, 22, 34, 245), outline=gold, width=max(2, px(3)))
        y = top + px(30)
        for ln in lines:
            d.text((w // 2, y), ln, font=f_item, fill=text, anchor="mt")
            y += line_h
        y += px(20)
        view = ListView(len(items), sel, rows=len(items))
        for i in view.visible():
            label = items[i]
            tw = measure(label)
            bx0, bx1 = x0 + px(60), x0 + panel_w - px(60)
            if i == view.sel:
                img = _highlight(img, [bx0, y, bx1, y + px(ROW_H) - px(8)], px(10), max(2, px(3)))
                d = ImageDraw.Draw(img)
                col = gold
            else:
                col = text
            d.text((w // 2, y + (px(ROW_H) - px(8)) // 2), fit_text(label, measure, bx1 - bx0 - px(40)),
                   font=f_item, fill=col, anchor="mm")
            y += px(ROW_H)
        d.rectangle([0, h - px(FOOTER_H), w, h], fill=fill_bar)
        d.text((px(MARGIN_X), h - px(FOOTER_H) + px(14)), HINT_DIALOG, font=f_small, fill=dim)
        return img.convert("RGBA"), view

    # lista com cabecalho
    head_lines = title.split("\n")
    head = fit_text(head_lines[0], lambda t: f_title.getlength(t), w - px(2 * MARGIN_X + 260))
    d.rectangle([0, 0, w, px(HEADER_H)], fill=fill_bar)
    d.text((px(MARGIN_X), px(24)), head, font=f_title, fill=text)
    count_txt = f"{sel + 1} / {len(items)}" if items else "0 / 0"
    d.text((w - px(MARGIN_X), px(34)), count_txt, font=f_small, fill=dim, anchor="ra")
    footer_top = h - px(FOOTER_H)
    body_top = px(HEADER_H) + px(28)
    if rows is None:
        rows = max(1, (footer_top - body_top - px(16)) // px(ROW_H))
    view = ListView(len(items), sel, rows=rows, top=top)
    for n, i in enumerate(view.visible()):
        yy = body_top + n * px(ROW_H)
        row_w = w - px(2 * MARGIN_X)
        if i == view.sel:
            img = _highlight(img, [px(MARGIN_X), yy, px(MARGIN_X) + row_w, yy + px(ROW_H) - px(8)],
                             px(10), max(2, px(3)))
            d = ImageDraw.Draw(img)
            col = gold
        else:
            col = text
        label = fit_text(items[i], measure, row_w - px(48))
        d.text((px(MARGIN_X) + px(24), yy + px(8)), label, font=f_item, fill=col)
    d.rectangle([0, footer_top, w, h], fill=fill_bar)
    d.text((px(MARGIN_X), footer_top + px(14)), HINT_LIST, font=f_small, fill=dim)
    return img.convert("RGBA"), view


# ----------------------------------------------------------------- janela SDL (so no aparelho)
# Codigos fixos do SDL2 (evita depender de nomes da biblioteca carregada).
# no caminho de controle, o aparelho reporta o botao fisico A como "b" (indice 1) e o B como "a" (0)
CB_A, CB_B, CB_X, CB_Y = 1, 0, 2, 3
CB_LSHOULDER, CB_RSHOULDER = 9, 10
CB_DPAD_UP, CB_DPAD_DOWN, CB_DPAD_LEFT, CB_DPAD_RIGHT = 11, 12, 13, 14
HAT_UP, HAT_RIGHT, HAT_DOWN, HAT_LEFT = 0x01, 0x02, 0x04, 0x08
KEY_RETURN, KEY_ESCAPE = 13, 27
JOY_A, JOY_B = 0, 1  # botoes crus (sem controle mapeado): indice 0 = A, 1 = B (como na v2/v3)
KEY_UP, KEY_DOWN, KEY_LEFT, KEY_RIGHT = 1073741906, 1073741905, 1073741904, 1073741903
KEY_PAGEUP, KEY_PAGEDOWN = 1073741899, 1073741902
REPEAT_DELAY, REPEAT_EVERY = 0.40, 0.11


def run_window(title, items, sel, font_path):
    import sdl2
    from sdl2 import SDL_Event

    if sdl2.SDL_Init(sdl2.SDL_INIT_VIDEO | sdl2.SDL_INIT_JOYSTICK | sdl2.SDL_INIT_GAMECONTROLLER) != 0:
        raise RuntimeError("SDL_Init: " + sdl2.SDL_GetError().decode("utf-8", "replace"))
    try:
        win = sdl2.SDL_CreateWindow(b"RomM Library", sdl2.SDL_WINDOWPOS_UNDEFINED, sdl2.SDL_WINDOWPOS_UNDEFINED,
                                    REF_W, REF_H, sdl2.SDL_WINDOW_FULLSCREEN_DESKTOP)
        if not win:
            raise RuntimeError("SDL_CreateWindow failed")
        rend = sdl2.SDL_CreateRenderer(win, -1, sdl2.SDL_RENDERER_ACCELERATED | sdl2.SDL_RENDERER_PRESENTVSYNC)
        if not rend:
            rend = sdl2.SDL_CreateRenderer(win, -1, sdl2.SDL_RENDERER_SOFTWARE)
        if not rend:
            raise RuntimeError("SDL_CreateRenderer failed")
        ow, oh = ctypes.c_int(0), ctypes.c_int(0)
        sdl2.SDL_GetRendererOutputSize(rend, ctypes.byref(ow), ctypes.byref(oh))
        w, h = ow.value, oh.value
        tex = sdl2.SDL_CreateTexture(rend, sdl2.SDL_PIXELFORMAT_ABGR8888, sdl2.SDL_TEXTUREACCESS_STREAMING, w, h)
        if not tex:
            raise RuntimeError("SDL_CreateTexture failed")

        # controles: o SDL_GameController cuida do mapeamento; joystick cru so se nao houver controle
        controllers = []
        for i in range(sdl2.SDL_NumJoysticks()):
            if sdl2.SDL_IsGameController(i):
                c = sdl2.SDL_GameControllerOpen(i)
                if c:
                    controllers.append(c)
        if not controllers:
            for i in range(sdl2.SDL_NumJoysticks()):
                sdl2.SDL_JoystickOpen(i)

        def paint(cur_sel, cur_top):
            img, view = draw_frame(title, items, cur_sel, w, h, font_path, top=cur_top)
            data = img.tobytes()
            sdl2.SDL_UpdateTexture(tex, None, ctypes.create_string_buffer(data, len(data)), w * 4)
            sdl2.SDL_RenderClear(rend)
            sdl2.SDL_RenderCopy(rend, tex, None, None)
            sdl2.SDL_RenderPresent(rend)
            return view

        # o numero de linhas visiveis depende da tela: a primeira pintura mede
        _, probe = draw_frame(title, items, sel, w, h, font_path)
        lv = ListView(len(items), sel, rows=probe.rows)
        view = paint(lv.sel, lv.top)
        lv.top = view.top

        ev = SDL_Event()
        held, held_since, last_step = 0, 0.0, 0.0
        result = None
        while result is None:
            got = sdl2.SDL_WaitEventTimeout(ctypes.byref(ev), 40)
            now = time.monotonic()
            step = 0
            if got:
                t = ev.type
                if t in (sdl2.SDL_CONTROLLERBUTTONUP, sdl2.SDL_KEYUP):
                    held = 0
                elif t == sdl2.SDL_JOYHATMOTION and ev.jhat.value == 0:
                    held = 0
                if t == sdl2.SDL_QUIT:
                    result = BACK
                elif t == sdl2.SDL_CONTROLLERBUTTONDOWN:
                    b = ev.cbutton.button
                    sys.stderr.write("ui_pm: controle %d\n" % b)
                    sys.stderr.flush()
                    if b == CB_DPAD_UP:
                        step = -1
                    elif b == CB_DPAD_DOWN:
                        step = 1
                    elif b == CB_LSHOULDER:
                        step = -lv.rows
                    elif b == CB_RSHOULDER:
                        step = lv.rows
                    elif b == CB_A:
                        result = lv.sel if items else BACK
                    elif b == CB_B:
                        result = BACK
                elif t == sdl2.SDL_JOYHATMOTION and not controllers:
                    v = ev.jhat.value
                    step = -1 if v & HAT_UP else 1 if v & HAT_DOWN else 0
                elif t == sdl2.SDL_JOYBUTTONDOWN and not controllers:
                    # diagnostico: indice do botao cru no log (LOG do app)
                    sys.stderr.write("ui_pm: botao cru %d\n" % ev.jbutton.button)
                    sys.stderr.flush()
                    if ev.jbutton.button == JOY_A:
                        result = lv.sel if items else BACK
                    elif ev.jbutton.button == JOY_B:
                        result = BACK
                elif t == sdl2.SDL_KEYDOWN:
                    k = ev.key.keysym.sym
                    if k == KEY_UP:
                        step = -1
                    elif k == KEY_DOWN:
                        step = 1
                    elif k == KEY_PAGEUP:
                        step = -lv.rows
                    elif k == KEY_PAGEDOWN:
                        step = lv.rows
                    elif k == KEY_RETURN and items:
                        result = lv.sel
                    elif k == KEY_ESCAPE:
                        result = BACK
                if step and result is None:
                    held = step
                    held_since = now
                    last_step = now
            elif held and now - held_since > REPEAT_DELAY and now - last_step >= REPEAT_EVERY:
                step = held
                last_step = now
            if step and result is None:
                lv.move(step)
                view = paint(lv.sel, lv.top)
                lv.top = view.top
        return result
    finally:
        sdl2.SDL_Quit()


def find_sdl_dir(candidates):
    """Primeiro diretorio que tem a libSDL2 (libSDL2-2.0.so*). None se nenhum tiver."""
    import glob

    for d in candidates:
        if glob.glob(os.path.join(d, "libSDL2-2.0.so*")):
            return d
    return None


# ----------------------------------------------------------------- entrada
def _arg(argv, name, default=None):
    if name in argv:
        i = argv.index(name)
        if i + 1 < len(argv):
            return argv[i + 1]
    return default


def main(argv):
    lib = _arg(argv, "--lib")
    if lib:
        sys.path.insert(0, lib)
    # PySDL2 aceita UM diretorio (nao uma lista). Se o ambiente ja traz um valor que nao e um
    # diretorio com a SDL2 (ex.: lista separada por ":"), ele e trocado pelo diretorio certo.
    cur = os.environ.get("PYSDL2_DLL_PATH", "")
    if not cur or ":" in cur or not find_sdl_dir([cur]):
        d = find_sdl_dir(["/usr/lib", "/usr/trimui/lib", "/mnt/SDCARD/System/lib"])
        if d:
            os.environ["PYSDL2_DLL_PATH"] = d
    title_file, items_file = _arg(argv, "--title-file"), _arg(argv, "--items-file")
    font = _arg(argv, "--font")
    sel = int(_arg(argv, "--sel", "0") or 0)
    try:
        with open(title_file, encoding="utf-8") as fh:
            title = fh.read().rstrip("\n")
        with open(items_file, encoding="utf-8") as fh:
            items = [ln.rstrip("\n") for ln in fh]
        if not os.path.isfile(font):
            raise FileNotFoundError(font)
        result = run_window(title, items, sel, font)
    except Exception as exc:  # qualquer falha: o shell usa o selector
        sys.stderr.write("ui_pm: %s\n" % exc)
        return EXIT_ERROR
    if result == BACK:
        return EXIT_BACK
    # o indice vai para um arquivo (--out-file), nao para a saida padrao: o terminal do
    # aparelho escreve sequencias de controle ([?25l...) na saida padrao e poluiam o resultado
    out_file = _arg(argv, "--out-file")
    if out_file:
        with open(out_file, "w", encoding="utf-8") as fh:
            fh.write("%d\n" % result)
    else:
        sys.stdout.write("%d\n" % result)
    return EXIT_OK


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
