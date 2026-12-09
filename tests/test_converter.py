"""Converter tests with synthetic PDFs (tests/fixtures/).

Usage: python -m unittest discover -s tests -v
"""

import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FIXTURES = ROOT / "tests" / "fixtures"

sys.path.insert(0, str(ROOT))

from converter import converter_pdf, converter_texto  # noqa: E402


def _itens_por_categoria(resultado: dict) -> dict[str, list[dict]]:
    return {c["nome"]: c["itens"] for c in resultado["categorias"]}


class TestConverterDuasCategorias(unittest.TestCase):
    def test_extracao_completa(self):
        resultado = converter_pdf(FIXTURES / "cardapio_2_categorias.pdf")
        por_cat = _itens_por_categoria(resultado)

        self.assertIn("Lanches", por_cat)
        self.assertIn("Bebidas", por_cat)

        lanches = {i["nome"]: i for i in por_cat["Lanches"]}
        self.assertEqual(lanches["X-Burger"]["preco"], 25.90)
        self.assertEqual(lanches["X-Bacon"]["preco"], 28.50)
        self.assertEqual(lanches["X-Tudo"]["preco"], 32.00)
        self.assertEqual(
            lanches["X-Tudo"]["descricao"], "pão, carne, queijo, bacon e ovo"
        )

        bebidas = {i["nome"]: i for i in por_cat["Bebidas"]}
        self.assertEqual(bebidas["Refrigerante lata"]["preco"], 6.00)
        self.assertEqual(bebidas["Suco de laranja 500 ml"]["preco"], 8.50)

    def test_cli_gera_json(self):
        saida = ROOT / "tests" / "saida_teste.json"
        proc = subprocess.run(
            [sys.executable, str(ROOT / "converter.py"),
             str(FIXTURES / "cardapio_2_categorias.pdf"), "-o", str(saida)],
            capture_output=True, text=True, cwd=ROOT,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        dados = json.loads(saida.read_text(encoding="utf-8"))
        total = sum(len(c["itens"]) for c in dados["categorias"])
        self.assertEqual(total, 5)
        saida.unlink(missing_ok=True)


class TestConverterSemPreco(unittest.TestCase):
    def test_item_sem_preco_e_formatos_diferentes(self):
        resultado = converter_pdf(FIXTURES / "cardapio_sem_preco.pdf")
        por_cat = _itens_por_categoria(resultado)

        pratos = {i["nome"]: i for i in por_cat["Pratos"]}
        # Price with a decimal point (25.90, no R$).
        self.assertEqual(pratos["Feijoada completa"]["preco"], 25.90)
        # Item without a price: preco None, and the next line becomes the description.
        self.assertIsNone(pratos["Lasanha bolonhesa"]["preco"])
        self.assertEqual(
            pratos["Lasanha bolonhesa"]["descricao"], "pão de alho e salada"
        )
        # "R$18,75" without a space.
        self.assertEqual(pratos["Strogonoff de frango"]["preco"], 18.75)

        pizzas = {i["nome"]: i for i in por_cat["Pizzas"]}
        self.assertEqual(pizzas["Pizza de calabresa"]["preco"], 45.00)

    def test_sem_categoria_vai_para_geral(self):
        resultado = converter_texto("X-Salada R$ 15,00\nSuco detox R$ 9,90\n")
        self.assertEqual(len(resultado["categorias"]), 1)
        self.assertEqual(resultado["categorias"][0]["nome"], "geral")
        self.assertEqual(len(resultado["categorias"][0]["itens"]), 2)


class TestErros(unittest.TestCase):
    def test_arquivo_inexistente(self):
        with self.assertRaises(FileNotFoundError):
            converter_pdf(ROOT / "nao_existe.pdf")


if __name__ == "__main__":
    unittest.main()
