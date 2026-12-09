"""Conversor de cardápio em PDF (texto) para JSON estruturado (Pedizzo).

Uso:
    python converter.py cardapio.pdf -o cardapio.json
    python converter.py cardapio.pdf            # imprime o JSON no stdout

Limitação conhecida: só funciona com PDFs que contêm texto embutido.
PDFs escaneados (imagem/foto) precisam de OCR, que NÃO está implementado.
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
        "Erro: a biblioteca 'pypdf' não está instalada.\n"
        "Instale com: pip install -r requirements.txt\n"
    )
    raise

CATEGORIA_PADRAO = "geral"

# Categorias comuns de cardápio (comparação sem acento / minúsculas).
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

# Preço no fim da linha: "R$ 25,90", "R$25,90", "25,90", "25.90", "1.250,00".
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
    """Converte '25,90' / '1.250,00' / '25.90' para float."""
    texto = texto.strip().replace("R$", "").strip()
    if "," in texto and "." in texto:
        texto = texto.replace(".", "").replace(",", ".")
    elif "," in texto:
        texto = texto.replace(",", ".")
    return float(texto)


def extrair_preco(linha: str) -> tuple[str, float | None]:
    """Separa nome e preço de uma linha. Retorna (nome, preco ou None)."""
    match = _PRECO_RE.search(linha)
    if not match:
        return linha.strip(), None
    nome = linha[: match.start()].strip()
    # Remove separadores entre nome e preço: "X-Burger ..... 25,90".
    nome = re.sub(r"[\s.\-–—:]+$", "", nome).strip()
    try:
        return nome, parse_preco(match.group(1))
    except ValueError:
        return linha.strip(), None


def _eh_categoria(linha: str, primeira_linha: bool) -> bool:
    """Decide se a linha é um título de seção (categoria)."""
    if not linha or len(linha) > 40:
        return False
    if _PRECO_RE.search(linha):
        return False
    normalizada = _sem_acento(linha.rstrip(":").strip().lower())
    if normalizada in CATEGORIAS_CONHECIDAS:
        return True
    if linha.rstrip().endswith(":"):
        return True
    # Título em CAIXA ALTA (ex.: "LANCHES"), sem dígitos.
    if (
        linha == linha.upper()
        and any(c.isalpha() for c in linha)
        and not any(c.isdigit() for c in linha)
        and not primeira_linha
    ):
        return True
    return False


def _eh_descricao(linha: str) -> bool:
    """Linha de descrição: começa minúscula ou é uma frase longa."""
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
    """Converte o texto extraído do PDF para a estrutura JSON do Pedizzo."""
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
        # Primeira linha do documento costuma ser o nome do restaurante.
        if primeiro_conteudo:
            primeiro_conteudo = False
            if not _eh_categoria(linha, primeira_linha=True) and not _PRECO_RE.search(linha):
                # Título do estabelecimento: ignora, salvo se for um item
                # sem preço logo no início (ex.: PDF sem título).
                # Heurística: se a próxima linha for categoria/item, é título.
                continue
        if _eh_categoria(linha, primeira_linha=False):
            garantir_categoria(linha.rstrip(":").strip())
            continue

        nome, preco = extrair_preco(linha)
        if preco is not None:
            # "Nome - descrição R$ 25,90": separa descrição embutida.
            descricao = ""
            if " - " in nome:
                nome, descricao = (p.strip() for p in nome.split(" - ", 1))
            if atual is None:
                garantir_categoria(CATEGORIA_PADRAO)
            atual["itens"].append(
                {"nome": nome, "preco": preco, "descricao": descricao}
            )
            continue

        # Linha sem preço.
        if atual is not None and atual["itens"] and _eh_descricao(linha):
            # Descrição do item anterior.
            anterior = atual["itens"][-1]
            anterior["descricao"] = (
                f"{anterior['descricao']} {linha}".strip()
                if anterior["descricao"]
                else linha
            )
            continue
        # Item sem preço (ex.: "Preço sob consulta").
        if len(linha) <= 60:
            if atual is None:
                garantir_categoria(CATEGORIA_PADRAO)
            atual["itens"].append({"nome": linha, "preco": None, "descricao": ""})
        # Linhas longas sem preço e sem item anterior são ignoradas
        # (rodapé, endereço, observações etc.).

    return {"categorias": [c for c in categorias if c["itens"]]}


def converter_pdf(caminho_pdf: Path) -> dict:
    if not caminho_pdf.exists():
        raise FileNotFoundError(f"Arquivo não encontrado: {caminho_pdf}")
    texto = extrair_texto_pdf(caminho_pdf)
    if not texto.strip():
        raise ValueError(
            "Não foi possível extrair texto deste PDF. "
            "Ele pode ser uma imagem/foto escaneada — OCR não é suportado."
        )
    return converter_texto(texto)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Converte cardápio em PDF (texto) para JSON estruturado (Pedizzo)."
    )
    parser.add_argument("pdf", type=Path, help="Arquivo PDF do cardápio")
    parser.add_argument("-o", "--output", type=Path, default=None,
                        help="Arquivo JSON de saída (padrão: stdout)")
    parser.add_argument("--indent", type=int, default=2,
                        help="Indentação do JSON (padrão: 2)")
    args = parser.parse_args(argv)

    try:
        resultado = converter_pdf(args.pdf)
    except FileNotFoundError as e:
        print(f"Erro: {e}", file=sys.stderr)
        return 1
    except ValueError as e:
        print(f"Erro: {e}", file=sys.stderr)
        return 1

    saida = json.dumps(resultado, ensure_ascii=False, indent=args.indent)
    if args.output:
        args.output.write_text(saida + "\n", encoding="utf-8")
        n_itens = sum(len(c["itens"]) for c in resultado["categorias"])
        print(
            f"OK: {n_itens} ite{'ns' if n_itens != 1 else 'm'} em "
            f"{len(resultado['categorias'])} categoria(s) -> {args.output}",
            file=sys.stderr,
        )
    else:
        print(saida)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
