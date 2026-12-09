# menu-pdf-converter

**[☕ Apoie no Ko-fi](https://ko-fi.com/otimitare)**

PDF menu to JSON converter — turn a text-based restaurant menu PDF into structured JSON ready to import into Pedizzo. Conversor de cardápio em PDF para JSON, pronto para importar no Pedizzo.

![Python](https://img.shields.io/badge/python-3.10%2B-blue)

Conversor de cardápio em PDF (com texto) para JSON estruturado, pronto para
importar no Pedizzo.

## O que faz

Lê um PDF de cardápio que contém texto embutido e extrai:

- **nome** do item
- **preço** (em reais, como número — ex.: `25.9`)
- **descrição** (quando informada na mesma linha após ` - ` ou na linha seguinte)
- **categoria**, detectada pelos títulos de seção do PDF (ex.: Lanches, Bebidas,
  Pizzas). Se o PDF não tiver seções, todos os itens vão para a categoria
  `"geral"`. Itens sem preço saem com `"preco": null`.

## Requisitos

- Python 3.10+
- Biblioteca `pypdf` (ver `requirements.txt`)

Nada é instalado globalmente: o projeto usa um ambiente virtual local (`.venv`).

## Como rodar

```bash
cd menu-pdf-converter
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt

# Converter e salvar o JSON
.venv/bin/python converter.py cardapio.pdf -o cardapio.json

# Ou imprimir o JSON no terminal
.venv/bin/python converter.py cardapio.pdf
```

Exemplo de saída:

```json
{
  "categorias": [
    {
      "nome": "Lanches",
      "itens": [
        { "nome": "X-Burger", "preco": 25.9, "descricao": "" },
        { "nome": "X-Tudo", "preco": 32.0, "descricao": "pão, carne, queijo, bacon e ovo" }
      ]
    },
    {
      "nome": "Bebidas",
      "itens": [
        { "nome": "Refrigerante lata", "preco": 6.0, "descricao": "" }
      ]
    }
  ]
}
```

Opções da CLI:

| Opção | Descrição |
| --- | --- |
| `pdf` | Arquivo PDF do cardápio (obrigatório) |
| `-o, --output` | Arquivo JSON de saída (sem ele, imprime no stdout) |
| `--indent` | Indentação do JSON (padrão: 2) |

## Formatos de preço aceitos

- `R$ 25,90` / `R$25,90` (formato brasileiro, com ou sem espaço)
- `25,90` (sem o símbolo R$)
- `25.90` (ponto como separador decimal)
- `1.250,00` (milhar com ponto, decimal com vírgula)

## Testes

Os testes usam PDFs sintéticos gerados com `reportlab`
(`tests/fixtures/`, gerados por `tests/make_fixtures.py`):

- `cardapio_2_categorias.pdf` — 2 categorias (Lanches e Bebidas), 5 itens,
  preços em R$.
- `cardapio_sem_preco.pdf` — item sem preço, descrição na linha seguinte e
  formatos de preço diferentes (`25.90`, `R$18,75`).

Para rodar:

```bash
.venv/bin/pip install -r requirements-dev.txt   # só na primeira vez (reportlab)
.venv/bin/python tests/make_fixtures.py          # regenera os PDFs de teste
.venv/bin/python -m unittest discover -s tests -v
```

Resultado atual: **5 testes, todos passando** (extração completa nas duas
fixtures, CLI gerando JSON, categoria padrão `"geral"` e erro de arquivo
inexistente).

## Limitações

- **Sem OCR.** PDFs escaneados (foto/imagem de cardápio, sem texto embutido)
  não são convertidos: o programa informa o erro e encerra. OCR é um trabalho
  futuro, fora do escopo desta versão.
- A detecção de categorias é heurística (lista de nomes comuns + títulos em
  caixa alta). Títulos de seção incomuns podem não ser reconhecidos e os itens
  caírem na categoria anterior ou em `"geral"`.
- A primeira linha do PDF é tratada como título do estabelecimento e ignorada
  (salvo se for uma categoria ou um item com preço).
- Layouts com várias colunas, tabelas ou preços fora do fim da linha podem
  extrair itens incompletos — revise o JSON gerado antes de importar no
  Pedizzo.
- Preços com centavos ausentes (ex.: `R$ 25`) são lidos como `25.0`.

## Estrutura

```
menu-pdf-converter/
├── converter.py            # CLI + extração e parsing do PDF
├── requirements.txt        # pypdf (execução)
├── requirements-dev.txt    # reportlab (gerar PDFs de teste)
├── README.md
└── tests/
    ├── make_fixtures.py    # gera os PDFs sintéticos
    ├── test_converter.py   # testes (unittest)
    └── fixtures/
        ├── cardapio_2_categorias.pdf
        └── cardapio_sem_preco.pdf
```
