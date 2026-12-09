"""Menu PDF (text) to structured JSON converter (Pedizzo).

Usage:
    python converter.py cardapio.pdf -o cardapio.json
    python converter.py cardapio.pdf            # prints the JSON to stdout

Known limitation: only works with PDFs that contain embedded text.
Scanned PDFs (image/photo) need OCR, which is NOT implemented.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

try:
    from pypdf import PdfReader
except ImportError:  # pragma: no cover
    sys.stderr.write(
        "Error: the 'pypdf' library is not installed.\n"
        "Install it with: pip install -r requirements.txt\n"
    )
    raise

CATEGORIA_PADRAO = "geral"

# Common menu categories (compared without accents / lowercase).
CATEGORIAS_CONHECIDAS = {
    "lanches", "bebidas", "pizzas", "porcoes", "porções", "sobremesas",
    "entradas", "pratos", "pratos principais", "salgados", "doces",
    "combos", "acompanhamentos", "cafes", "cafés", "café da manhã",
    "massas", "saladas", "sucos", "refrigerantes", "cervejas", "vinhos",
    "drinks", "petiscos", "sanduiches", "sanduíches", "hamburgueres",
    "hambúrgueres", "espetos", "marmitas", "rodizio", "rodízio",
    "sorvetes", "bolos", "tortas", "churrasco", "peixes", "frutos do mar",
    "vegetariano", "vegano", "kids", "infantil", "promoções", "promocoes",
    "ofertas", "montar pizza", "adicionais", "extras", "molhos",
}

# Price at the end of the line: "R$ 25,90", "R$25,90", "25,90", "25.90", "1.250,00".
_PRECO_RE = re.compile(
    r"(?:R\$\s*)?(\d{1,3}(?:\.\d{3})*,\d{2}|\d+,\d{2}|\d+\.\d{2}|\d+)\s*$"
)


def _sem_acento(texto: str) -> str:
    import unicodedata

    return "".join(
        c for c in unicodedata.normalize("NFD", texto)
        if unicodedata.category(c) != "Mn"
    )


def parse_preco(texto: str) -> float:
    """Converts '25,90' / '1.250,00' / '25.90' to float."""
    texto = texto.strip().replace("R$", "").strip()
    if "," in texto and "." in texto:
        texto = texto.replace(".", "").replace(",", ".")
    elif "," in texto:
        texto = texto.replace(",", ".")
    return float(texto)


def extrair_preco(linha: str) -> tuple[str, float | None]:
    """Splits a line into name and price. Returns (name, price or None)."""
    match = _PRECO_RE.search(linha)
    if not match:
        return linha.strip(), None
    nome = linha[: match.start()].strip()
    # Removes separators between name and price: "X-Burger ..... 25,90".
    nome = re.sub(r"[\s.\-–—:]+$", "", nome).strip()
    try:
        return nome, parse_preco(match.group(1))
    except ValueError:
        return linha.strip(), None


def _eh_categoria(linha: str, primeira_linha: bool) -> bool:
    """Decides whether the line is a section heading (category)."""
    if not linha or len(linha) > 40:
        return False
    if _PRECO_RE.search(linha):
        return False
    normalizada = _sem_acento(linha.rstrip(":").strip().lower())
    if normalizada in CATEGORIAS_CONHECIDAS:
        return True
    if linha.rstrip().endswith(":"):
        return True
    # ALL-CAPS heading (e.g. "LANCHES"), no digits.
    if (
        linha == linha.upper()
        and any(c.isalpha() for c in linha)
        and not any(c.isdigit() for c in linha)
        and not primeira_linha
    ):
        return True
    return False


def _eh_descricao(linha: str) -> bool:
    """Description line: starts lowercase or is a long sentence."""
    if not linha:
        return False
    return linha[0].islower() or len(linha) > 60


def extrair_texto_pdf(caminho: Path) -> str:
    leitor = PdfReader(str(caminho))
    paginas = []
    for pagina in leitor.pages:
        paginas.append(pagina.extract_text() or "")
    return "\n".join(paginas)


def converter_texto(texto: str) -> dict:
    """Converts the text extracted from the PDF to the Pedizzo JSON structure."""
    linhas = [ln.strip() for ln in texto.splitlines()]
    linhas = [ln for ln in linhas if ln]

    categorias: list[dict] = []
    atual: dict | None = None

    def garantir_categoria(nome: str) -> dict:
        nonlocal atual
        for cat in categorias:
            if cat["nome"].lower() == nome.lower():
                atual = cat
                return cat
        cat = {"nome": nome, "itens": []}
        categorias.append(cat)
        atual = cat
        return cat

    primeiro_conteudo = True
    for linha in linhas:
        # The first line of the document is usually the restaurant name.
        if primeiro_conteudo:
            primeiro_conteudo = False
            if not _eh_categoria(linha, primeira_linha=True) and not _PRECO_RE.search(linha):
                # Establishment name: ignore, unless it is an item
                # without a price right at the start (e.g. PDF without a title).
                # Heuristic: if the next line is a category/item, it is a title.
                continue
        if _eh_categoria(linha, primeira_linha=False):
            garantir_categoria(linha.rstrip(":").strip())
            continue

        nome, preco = extrair_preco(linha)
        if preco is not None:
            # "Nome - descrição R$ 25,90": splits out the embedded description.
            descricao = ""
            if " - " in nome:
                nome, descricao = (p.strip() for p in nome.split(" - ", 1))
            if atual is None:
                garantir_categoria(CATEGORIA_PADRAO)
            atual["itens"].append(
                {"nome": nome, "preco": preco, "descricao": descricao}
            )
            continue

        # Line without a price.
        if atual is not None and atual["itens"] and _eh_descricao(linha):
            # Description of the previous item.
            anterior = atual["itens"][-1]
            anterior["descricao"] = (
                f"{anterior['descricao']} {linha}".strip()
                if anterior["descricao"]
                else linha
            )
            continue
        # Item without a price (e.g. "Preço sob consulta").
        if len(linha) <= 60:
            if atual is None:
                garantir_categoria(CATEGORIA_PADRAO)
            atual["itens"].append({"nome": linha, "preco": None, "descricao": ""})
        # Long lines without a price and without a previous item are ignored
        # (footer, address, notes, etc.).

    return {"categorias": [c for c in categorias if c["itens"]]}


def converter_pdf(caminho_pdf: Path) -> dict:
    if not caminho_pdf.exists():
        raise FileNotFoundError(f"File not found: {caminho_pdf}")
    texto = extrair_texto_pdf(caminho_pdf)
    if not texto.strip():
        raise ValueError(
            "Could not extract text from this PDF. "
            "It may be a scanned image/photo — OCR is not supported."
        )
    return converter_texto(texto)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Converts a menu PDF (text) to structured JSON (Pedizzo)."
    )
    parser.add_argument("pdf", type=Path, help="Menu PDF file")
    parser.add_argument("-o", "--output", type=Path, default=None,
                        help="Output JSON file (default: stdout)")
    parser.add_argument("--indent", type=int, default=2,
                        help="JSON indentation (default: 2)")
    args = parser.parse_args(argv)

    try:
        resultado = converter_pdf(args.pdf)
    except FileNotFoundError as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1
    except ValueError as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1

    saida = json.dumps(resultado, ensure_ascii=False, indent=args.indent)
    if args.output:
        args.output.write_text(saida + "\n", encoding="utf-8")
        n_itens = sum(len(c["itens"]) for c in resultado["categorias"])
        print(
            f"OK: {n_itens} item{'s' if n_itens != 1 else ''} in "
            f"{len(resultado['categorias'])} categor(ies) -> {args.output}",
            file=sys.stderr,
        )
    else:
        print(saida)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
