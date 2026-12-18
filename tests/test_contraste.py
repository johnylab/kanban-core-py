"""Contraste WCAG dos tokens (tokens.css), claro e escuro. Sem navegador.

Texto >= 4,5:1 sobre background, column e card; border-strong >= 3:1 sobre card.
"""
import re
import unittest
from pathlib import Path

TOKENS = Path(__file__).resolve().parent.parent / "kanban_core" / "web" / "tokens.css"
TEXTO = ("text", "muted", "accent", "danger", "warning", "success")
FUNDOS = ("background", "column", "card")


def luminancia(cor):
    h = cor.lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    canais = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    r, g, b = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in canais]
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def razao(a, b):
    x, y = sorted((luminancia(a), luminancia(b)), reverse=True)
    return (x + 0.05) / (y + 0.05)


def temas():
    css = TOKENS.read_text()
    claro, _, escuro = css.partition("@media(prefers-color-scheme:dark)")
    lido = lambda s: dict(re.findall(r"--([a-z-]+):\s*(#[0-9a-fA-F]{3,6})", s))
    c = lido(claro)
    return {"claro": c, "escuro": {**c, **lido(escuro)}}


class Contraste(unittest.TestCase):
    def test_texto_aa(self):
        for nome, t in temas().items():
            for tok in TEXTO:
                for fundo in FUNDOS:
                    with self.subTest(tema=nome, token=tok, fundo=fundo):
                        self.assertGreaterEqual(razao(t[tok], t[fundo]), 4.5)

    def test_borda_de_controle(self):
        for nome, t in temas().items():
            with self.subTest(tema=nome):
                self.assertGreaterEqual(razao(t["border-strong"], t["card"]), 3.0)

    def test_texto_do_botao_principal(self):
        for nome, t in temas().items():
            with self.subTest(tema=nome):
                self.assertGreaterEqual(razao(t["on-primary"], t["primary"]), 4.5)

    def test_escuro_e_escuro(self):
        # o pedido original: fundo realmente escuro (luminância relativa baixa)
        self.assertLess(luminancia(temas()["escuro"]["background"]), 0.02)
        self.assertLess(luminancia(temas()["escuro"]["card"]), 0.05)


if __name__ == "__main__":
    unittest.main()
