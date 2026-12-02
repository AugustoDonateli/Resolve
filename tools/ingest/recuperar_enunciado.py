"""Recupera o enunciado (texto-base) que o enem-api perdeu, a partir do texto do PDF oficial (só páginas com texto
legível; OCR não serve de fonte de texto). Pega o trecho da questão entre o cabeçalho "QUESTÃO n" e o início do comando
(que o enem-api tem), tira cabeçalhos e rodapés de página e só aceita o resultado se ele parecer prosa limpa.

Uso como módulo: recover(year, day, booklet, position, command_text) -> lista de blocos ou None (com o motivo).
"""
import re
import unicodedata
from functools import lru_cache
from pathlib import Path

import pdfplumber

import importar_enemapi as m

NOISE = re.compile(r"(\*[A-Z0-9]+\*|Página|PÁGINA|Caderno|CADERNO|Questões de|QUESTÕES DE|E SUAS TECNOLOGIAS|ENEM ?20\d\d|^\d+$|^[A-Z]{2} - \d)", re.I)


@lru_cache(maxsize=None)
def booklet_text(path: str) -> tuple[str, frozenset]:
    """Texto do caderno na ordem de leitura (colunas) e o conjunto de páginas que precisaram de OCR."""
    texts, ocr_pages = [], set()
    with pdfplumber.open(path) as pdf:
        for p in pdf.pages:
            m.OCR_USED.clear()
            texts.append(m.page_text(p))
            if m.OCR_USED:
                ocr_pages.add(p.page_number)
    return "\n".join(texts), frozenset(ocr_pages)


def norm_ws(s: str) -> str:
    return re.sub(r"\s+", " ", unicodedata.normalize("NFC", s)).strip().lower()


def recover(year: int, day: int, booklet: int, position: int, command: str, pdf_path: str, page: int,
            has_figure: bool = False) -> tuple[list | None, str]:
    full, ocr_pages = booklet_text(pdf_path)
    ocr = page in ocr_pages
    heads = [(mm.start(), int(mm.group(1))) for mm in re.finditer(m.HEAD, full)]
    starts = [s for s, n in heads if n == position]
    if len(starts) != 1:
        return None, "cabeçalho da questão não achado uma vez só"
    start = starts[0]
    nxt = min([s for s, n in heads if s > start] or [len(full)])
    seg = full[start:nxt]
    seg = re.sub(m.HEAD, "", seg, count=1)
    # início do comando: as 5 primeiras palavras do comando do enem-api, ignorando caixa e espaços
    cw = m.WORD.findall(command)[:5]
    if len(cw) < 3:
        return None, "comando curto demais para localizar"
    pat = r"[\W\d_]+".join(re.escape(w) for w in cw)
    hit = list(re.finditer(pat, seg, re.I))
    if len(hit) != 1:
        return None, "início do comando não achado uma vez só"
    body = seg[:hit[0].start()]
    lines = [l.strip() for l in body.split("\n")]
    lines = [l for l in lines if l and not NOISE.search(l)]
    if has_figure:
        # rótulos da figura (eixos, meses, unidades) entram no texto do PDF: linha sem palavra de 4+ letras sai
        lines = [l for k, l in enumerate(lines) if k == 0 or sum(1 for w in m.WORD.findall(l) if len(w) >= 4) >= 2]
    if not lines:
        return None, "sem texto antes do comando"
    if sum(1 for l in lines if sum(c.isupper() for c in l) > 0.6 * max(1, sum(c.isalpha() for c in l))) > 0.25 * len(lines):
        return None, "texto em maiúsculas (balão de tirinha ou cartaz na figura)"
    words = [len(m.WORD.findall(l)) for l in lines]
    if sum(words) < 15:
        return None, "texto curto demais"
    # prosa limpa: a maioria das linhas tem frase (4+ palavras); linhas de rótulo de gráfico derrubam a proporção
    if sum(1 for n in words if n >= 4) < 0.75 * len(lines):
        return None, "texto parece ter rótulos de figura misturados"
    if ocr:
        # texto do OCR só vale se quase todas as palavras existirem no dicionário das provas com texto legível
        ws = [m.norm(w) for l in lines for w in m.WORD.findall(l) if len(w) > 2]
        if not ws or sum(1 for w in ws if w in m.dictionary()) < 0.97 * len(ws):
            return None, "OCR com palavras fora do dicionário"
    text = "\n".join(lines)
    text = re.sub(r"-\n(?=[a-zà-ú])", "", text)  # palavra partida no fim da linha
    blocks = m.reflow_blocks([{"id": "r1", "type": "paragraph", "text": m.clean_inline(text)}])
    return blocks, "ok"
