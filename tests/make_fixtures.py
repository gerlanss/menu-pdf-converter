"""Generates the synthetic test PDFs in tests/fixtures/.

Usage: python tests/make_fixtures.py
Requires: reportlab (requirements-dev.txt)
"""

from pathlib import Path

from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

FIXTURES = Path(__file__).parent / "fixtures"


def _pdf(caminho: Path, linhas: list[str]) -> None:
    c = canvas.Canvas(str(caminho), pagesize=A4)
    y = 800
    for linha in linhas:
        c.drawString(60, y, linha)
        y -= 22
        if y < 60:
            c.showPage()
            y = 800
    c.save()


def main() -> None:
    FIXTURES.mkdir(parents=True, exist_ok=True)

    # Fixture 1: 2 categories, prices in R$ (Brazilian format).
    _pdf(FIXTURES / "cardapio_2_categorias.pdf", [
        "Lanchonete do Zé",
        "Lanches",
        "X-Burger R$ 25,90",
        "X-Bacon R$ 28,50",
        "X-Tudo - pão, carne, queijo, bacon e ovo R$ 32,00",
        "Bebidas",
        "Refrigerante lata R$ 6,00",
        "Suco de laranja 500 ml R$ 8,50",
    ])

    # Fixture 2: item without a price + different price formats.
    _pdf(FIXTURES / "cardapio_sem_preco.pdf", [
        "Restaurante Sabor Caseiro",
        "Pratos",
        "Feijoada completa 25.90",
        "Lasanha bolonhesa",
        "pão de alho e salada",
        "Strogonoff de frango R$18,75",
        "Pizzas",
        "Pizza de calabresa R$ 45,00",
    ])

    print(f"Fixtures generated in {FIXTURES}")


if __name__ == "__main__":
    main()
