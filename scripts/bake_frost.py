#!/usr/bin/env python3
"""Gera assets/hub-frost.webp: o fundo do Hub já desfocado, para o vidro do banner.

Roda à mão (pip install pillow) só quando hub-background.webp mudar. O desfoque vem pronto
porque num SVG animado o navegador redesenha a imagem a cada quadro, e um filtro de
desfoque ao vivo custaria isso em toda visita ao perfil.
"""
from pathlib import Path

from PIL import Image, ImageEnhance, ImageFilter

ASSETS = Path(__file__).resolve().parent.parent / "assets"
SIZE = 1120  # o fundo ocupa 1120 unidades de largura no banner: 1 px por unidade

img = Image.open(ASSETS / "hub-background.webp").convert("RGB").resize((SIZE, SIZE), Image.LANCZOS)
img = img.filter(ImageFilter.GaussianBlur(24))  # desfoque de 24 px do DESIGN.md
img = ImageEnhance.Color(img).enhance(1.1)  # saturate(1.1) do vidro do Hub
img.save(ASSETS / "hub-frost.webp", quality=85)
print((ASSETS / "hub-frost.webp").stat().st_size // 1024, "KB")
