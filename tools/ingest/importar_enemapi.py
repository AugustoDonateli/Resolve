"""Importa uma edição a partir do repositório público enem-api (texto pronto), com conferência automática.

Uso:
    python baixar_enemapi.py 2023                      # antes: texto e figuras em raw/enemapi/2023
    python importar_enemapi.py 2023 <carga.json>       # relatório, figuras em PNG e a carga
    node enviar_figuras.mjs raw/enemapi/2023/carga/figs  # figuras para editorial/figuras (sessão de editor)
    node carregar_enemapi.mjs <carga.json>              # import_official_items, em lotes (sessão de editor)

Conferência (substitui a leitura do PDF inteiro):
  1. gabarito: a prova azul de cada área é achada nos microdados do Inep (ITENS_PROVA) pela sequência de
     gabaritos; cada questão só entra se a letra do enem-api for a mesma do Inep. Anuladas ficam fora.
  2. texto: toda palavra precisa existir no PDF oficial do mesmo caderno. Palavra grudada que se separa em
     palavras do PDF é corrigida ("dareceita" → "da receita"); letra cirílica com cara de latina é trocada.
     O que sobrar retém a questão.
  3. forma: 5 alternativas com conteúdo, sem fórmula em LaTeX, sem figura quebrada e sem figura no meio
     da frase (fórmula como imagem). Questão retida vai para o relatório, para correção pelo PDF.
"""
from __future__ import annotations

import csv
import hashlib
import io
import json
import re
import sys
import unicodedata
import zipfile
from collections import defaultdict
from pathlib import Path

import pdfplumber
from PIL import Image

ROOT = Path(__file__).resolve().parent
REPO = ROOT.parents[1]
INEP = Path("/home/user/inep")
LETTERS = "ABCDE"
CYR = str.maketrans({"Т": "T", "Е": "E", "Х": "X", "О": "O", "І": "I", "А": "A", "С": "C", "Р": "P", "М": "M", "Н": "H", "К": "K", "В": "B",
                     "а": "a", "е": "e", "о": "o", "р": "p", "с": "c", "х": "x", "і": "i"})
IMG = re.compile(r"!\[[^\]]*\]\(([^)]+)\)")
WORD = re.compile(r"[A-Za-zÀ-ÖØ-öø-ÿ]+")


UNSAFE = re.compile(r"(<[a-zA-Z][a-zA-Z0-9-]*([\s/][^<>]*)?>|</[a-zA-Z][^<>]*>|<[!?])|[\u202a-\u202e\u2066-\u2069\u200e\u200f\x01-\x08\x0b\x0c\x0e-\x1f\x7f]")
UNSAFE_CI = re.compile(r"(javascript\s*:|vbscript\s*:|data\s*:\s*text/html|\bon[a-z]{3,}\s*=|&#x?0*3c;?|&lt;\s*script)", re.I)


def area_of(pos: int, year: int = 2023) -> str:
    """Área pela posição. Até 2016 o 1º dia era Humanas e Natureza (1–90) e o 2º, Linguagens e Matemática (91–180)."""
    if year <= 2009:
        return "CN" if pos <= 45 else "CH" if pos <= 90 else "LC" if pos <= 135 else "MT"  # 2009: Natureza antes de Humanas
    if year <= 2016:
        return "CH" if pos <= 45 else "CN" if pos <= 90 else "LC" if pos <= 135 else "MT"
    return "LC" if pos <= 45 else "CH" if pos <= 90 else "CN" if pos <= 135 else "MT"


def language_positions(year: int) -> range:
    if year <= 2009:
        return range(0)  # a língua estrangeira entrou no Enem em 2010
    return range(91, 96) if year <= 2016 else range(1, 6)


def norm(w: str) -> str:
    return unicodedata.normalize("NFC", w).lower()


# ---------------------------------------------------------------- PDF oficial: vocabulário e página da questão

HEAD = re.compile(r"(?:QUEST[ÃA]O|Quest[ãa]o)\s+(\d{1,3})\b")


_DICT: set[str] | None = None


def dictionary() -> set[str]:
    """Palavras de todas as provas com texto legível em raw/enem-*/ (cache em raw/dicionario.json)."""
    global _DICT
    if _DICT is None:
        cache = ROOT / "raw" / "dicionario.json"
        if cache.exists():
            _DICT = set(json.loads(cache.read_text()))
        else:
            words: set[str] = set()
            for pdf_path in sorted((ROOT / "raw").glob("enem-*/*_PV_*.pdf")):
                with pdfplumber.open(pdf_path) as pdf:
                    for pg in pdf.pages:
                        t = pg.extract_text() or ""
                        if t.count("(cid:") <= 20:
                            words |= {norm(x) for x in WORD.findall(re.sub(r"-\s*\n\s*", "", t))} | {norm(x) for x in WORD.findall(t)}
            cache.write_text(json.dumps(sorted(words), ensure_ascii=False))
            _DICT = words
    return _DICT


def figure_words(figs: list[dict]) -> int:
    """Palavras que o OCR acha nas figuras da questão (cache em raw/ocr_figs): o enem-api às vezes traz o texto como imagem."""
    import subprocess
    out = ROOT / "raw" / "ocr_figs"
    out.mkdir(parents=True, exist_ok=True)
    n = 0
    for f in figs:
        if "sha" not in f:
            continue
        txt = out / f"{f['sha']}.txt"
        if not txt.exists():
            png = next((ROOT / "raw" / "enemapi").glob(f"*/carga/figs/{f['sha']}.png"), None)
            if png is None:
                continue
            txt.write_text(subprocess.run(["tesseract", str(png), "-", "-l", "por+eng+spa", "--psm", "3"], capture_output=True, text=True).stdout)
        n += len([w for w in WORD.findall(txt.read_text()) if len(w) > 2])
    return n


OCR_DIR = ROOT / "raw" / "ocr"
OCR_USED: list[str] = []  # páginas lidas por OCR no caderno em processamento
OCR_MODE = False  # caderno com OCR: o PDF confere, mas não corrige o texto


def ocr_crop(p, box, key: str) -> str:
    """OCR (tesseract, por+eng+spa) de um recorte da página, com cache em raw/ocr. Usado quando o PDF não tem texto legível."""
    import subprocess
    OCR_DIR.mkdir(parents=True, exist_ok=True)
    out = OCR_DIR / f"{key}.txt"
    if out.exists():
        return out.read_text()
    img = OCR_DIR / f"{key}.png"
    p.crop(box).to_image(resolution=220).save(str(img))
    txt = subprocess.run(["tesseract", str(img), "-", "-l", "por+eng+spa", "--psm", "4"], capture_output=True, text=True).stdout
    img.unlink()
    out.write_text(txt)
    return txt


LIG = re.compile(r"((?<=[A-Za-záéíóúâêôãõç])|(?<![A-Za-záéíóúâêôãõç]))(ff[il]|f[fil]) (?=[a-záéíóúâêôãõç])")


def page_text(p) -> str:
    return LIG.sub(r"\2", _page_text(p))  # ligadura fi/fl lida com espaço ("biografi a") volta a ser uma palavra


def _page_text(p) -> str:
    """Texto da página; em página de duas colunas (nenhuma palavra cruza o meio), lê a coluna da esquerda e depois a da direita.
    Página cujo texto sai em códigos (fonte sem tabela de caracteres, como no Enem 2021) vai para o OCR, coluna por coluna."""
    raw = p.extract_text() or ""
    garbled = len(re.findall(r"[!\"#$%&'()*+,\-./:;<=>?@\[\]^_`{|}~]{6,}", raw))  # linha em fonte sem tabela, sem "(cid:" (2011)
    if raw.count("(cid:") > 20 or garbled >= 3:
        w, h = float(p.width), float(p.height)
        key = f"{Path(p.pdf.stream.name).stem}-p{p.page_number}"
        OCR_USED.append(key)
        return ocr_crop(p, (0, 0, w / 2, h), key + "-e") + "\n" + ocr_crop(p, (w / 2, 0, w, h), key + "-d")
    w = float(p.width)
    words = p.extract_words()
    mid = w / 2
    crossing = sum(1 for x in words if x["x0"] < mid - 2 and x["x1"] > mid + 2)
    if words and crossing <= max(2, 0.01 * len(words)):
        left = p.crop((0, 0, mid, float(p.height))).extract_text() or ""
        right = p.crop((mid, 0, w, float(p.height))).extract_text() or ""
        return left + "\n" + right
    return p.extract_text() or ""


REGION_RAW: dict[int, str] = {}  # texto da questão no PDF, com pontuação (para saber se a separação é por espaço ou hífen)
REGION_TEXT: dict[int, str] = {}  # texto da questão no PDF (palavras normalizadas), do caderno em processamento


def regions(full: str) -> dict[int, set[str]]:
    """Palavras do PDF por questão: do cabeçalho "QUESTÃO n" até o próximo (as de língua aparecem duas vezes)."""
    heads = [(m.start(), int(m.group(1))) for m in re.finditer(HEAD, full)]
    out: dict[int, set[str]] = defaultdict(set)
    for k, (start, n) in enumerate(heads):
        end = heads[k + 1][0] if k + 1 < len(heads) else len(full)
        seg = full[start:end]
        out[n] |= {norm(w) for w in WORD.findall(seg)} | {norm(w) for w in WORD.findall(re.sub(r"-\s*\n\s*", "", seg))}
        REGION_TEXT[n] = REGION_TEXT.get(n, "") + " " + " ".join(norm(w) for w in WORD.findall(re.sub(r"-\s*\n\s*", "", seg)))
        REGION_RAW[n] = REGION_RAW.get(n, "") + " " + re.sub(r"\s+", " ", norm(re.sub(r"-\s*\n\s*", "-", seg)))
    return out


def pdf_index(path: Path) -> tuple[set[str], dict[int, int], tuple[float, float], dict[int, set[str]]]:
    words: set[str] = set()
    page_of: dict[int, int] = {}
    texts: list[str] = []
    with pdfplumber.open(path) as pdf:
        size = (float(pdf.pages[1].width), float(pdf.pages[1].height))
        for i, p in enumerate(pdf.pages, start=1):
            t = page_text(p)
            words |= {norm(w) for w in WORD.findall(t)}
            words |= {norm(w) for w in WORD.findall(re.sub(r"-\s*\n\s*", "", t))}  # palavra partida no fim da linha
            for m in re.finditer(HEAD, t):
                page_of.setdefault(int(m.group(1)), i)
            texts.append(t)
    return words, page_of, size, regions("\n".join(texts))


def lev(a: str, b: str, cap: int = 3) -> int:
    if abs(len(a) - len(b)) > cap:
        return cap + 1
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


def nearest(tok: str, region: set[str]) -> str | None:
    """Palavra da mesma questão no PDF a 1 letra (palavras curtas) ou 2 letras de distância, se for a única."""
    low = norm(tok)
    if len(low) < 4:
        return None
    cap = 1 if len(low) < 10 else 2
    best = sorted((lev(low, w), w) for w in region if abs(len(w) - len(low)) <= cap and w[:1].isalpha() and low not in w and w not in low)
    best = [x for x in best if x[0] <= cap]
    if not best or (len(best) > 1 and best[1][0] == best[0][0]):
        return None
    f = best[0][1]
    if tok[0] == "l" and f[0] == "i" and tok[1:2] == f[1:2]:
        return f.capitalize()  # "I" maiúsculo lido como "l" ("llitch" → "Ilitch")
    return f.upper() if tok.isupper() else f.capitalize() if tok[0].isupper() else f


SMALL = {"a", "o", "e", "é", "à", "da", "de", "do", "das", "dos", "em", "no", "na", "nos", "nas", "os", "as", "um", "uma", "se", "ao", "aos",
         "que", "por", "com", "sem", "seu", "sua", "mas", "ou", "já", "há", "não", "el", "la", "los", "las", "en", "y", "the", "of", "to", "and", "in", "is", "on"}


def strip_accents(w: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", w.lower()) if unicodedata.category(c) != "Mn")


def accent_fix(tok: str, plain: dict[str, set[str]]) -> str | None:
    """Mesma palavra do PDF sem (ou com outro) acento → a forma do PDF, se for única. Mantém a caixa."""
    if strip_accents(tok) != tok.lower():
        return None  # só acrescenta acento que faltava; nunca tira nem troca
    forms = plain.get(strip_accents(tok)) or set()
    if len(forms) != 1:
        return None
    f = next(iter(forms))
    return f.upper() if tok.isupper() else f.capitalize() if tok[0].isupper() else f


def split_known(tok: str, vocab: set[str]) -> list[str] | None:
    """Separa uma palavra grudada em palavras do PDF (menor número de partes, cada uma com 2+ letras ou 'a/e/o')."""
    low = norm(tok)
    n = len(low)
    best: list[list[int] | None] = [None] * (n + 1)
    best[0] = []
    for i in range(n):
        if best[i] is None:
            continue
        for j in range(i + 1, n + 1):
            part = low[i:j]
            if (part in SMALL or (len(part) >= 4 and part in vocab)) and j - i <= n:
                cand = best[i] + [j]
                if best[j] is None or len(cand) < len(best[j]):
                    best[j] = cand
    if best[n] is None or not 2 <= len(best[n]) <= 3:
        return None
    cuts = [0] + best[n]
    return [tok[cuts[k]:cuts[k + 1]] for k in range(len(cuts) - 1)]


PLAIN: dict[int, dict[str, set[str]]] = {}
REGION_TEXT_CUR = ""
REGION_RAW_CUR = ""
CUR_LANG = None


def fix_text(text: str, vocab: set[str], log: list[str], problems: list[str], region: set[str] = frozenset()) -> str:
    text = unicodedata.normalize("NFC", text).translate(CYR)  # acento como caractere combinante ("a" + "^") vira uma letra
    plain = PLAIN.get(id(vocab))
    if plain is None:
        plain = defaultdict(set)
        for v in vocab:
            plain[strip_accents(v)].add(v)
        PLAIN[id(vocab)] = plain

    def repl(m: re.Match) -> str:
        w = m.group(0)
        if norm(w) in vocab or len(w) <= 2:
            return w
        if any(c.isupper() for c in w[1:]) and any(c.islower() for c in w):
            problems.append(f"notação fora do PDF: {w}")  # fórmula ou sigla mista (CaCl, AQnB): conferir à mão
            return w
        if OCR_MODE:
            d = dictionary()
            if strip_accents(w) in plain or norm(w) in d or re.fullmatch(r"[IVXLC]+", w):
                return w  # presente (o OCR perde acentos) ou palavra que existe em outra prova: erro do OCR, fica a do texto
            near = nearest(w, region)
            if near and norm(near) in d:
                seg = m.string
                prev, nxt = WORD.findall(seg[:m.start()])[-1:], WORD.findall(seg[m.end():])[:1]
                rt = f" {REGION_TEXT_CUR} "
                if (prev and f" {norm(prev[0])} {norm(near)} " in rt) or (nxt and f" {norm(near)} {norm(nxt[0])} " in rt):
                    log.append(f"{w} → {near} (OCR da questão; palavra de dicionário)")
                    return near
            al = align_fix(m)
            if al:
                log.append(f"{w} → {al} (alinhado ao OCR; palavra de dicionário)")
                return al
            problems.append(f"palavra fora do PDF: {w}")
            return w
        acc = accent_fix(w, plain)
        if acc and acc != w:
            log.append(f"{w} → {acc}")
            return acc
        near = nearest(w, region)
        if near and norm(near) != norm(w):
            # só troca no mesmo ponto do texto: a palavra parecida aparece no PDF ao lado da mesma vizinha
            seg = m.string
            prev = WORD.findall(seg[:m.start()])[-1:]
            nxt = WORD.findall(seg[m.end():])[:1]
            rt = f" {REGION_TEXT_CUR} "
            if not ((prev and f" {norm(prev[0])} {norm(near)} " in rt) or (nxt and f" {norm(near)} {norm(nxt[0])} " in rt)):
                near = None
        if near and norm(near) != norm(w):
            log.append(f"{w} → {near} (PDF da questão)")
            return near
        parts = split_known(w, region or vocab) if len(w) >= 6 and not OCR_MODE else None
        if parts:
            low = [norm(x) for x in parts]
            for sep in (" ", "-"):
                if sep.join(low) in REGION_RAW_CUR:
                    log.append(f"{w} → {sep.join(parts)}")
                    return sep.join(parts)
        al = align_fix(m)
        if al:
            log.append(f"{w} → {al} (alinhado ao PDF)")
            return al
        problems.append(f"palavra fora do PDF: {w}")
        return w

    def align_fix(m: re.Match) -> str | None:
        """O que o PDF tem entre as mesmas duas palavras de antes e de depois (uma ou duas palavras), se for único."""
        seg = m.string
        prev = [norm(x) for x in WORD.findall(seg[:m.start()])[-2:]]
        nxt = [norm(x) for x in WORD.findall(seg[m.end():])[:2]]
        if len(prev) < 2 or len(nxt) < 2:
            return None
        rt = REGION_TEXT_CUR.split()
        found = set()
        for k in range(len(rt) - 4):
            if rt[k:k + 2] != prev:
                continue
            if rt[k + 3:k + 5] == nxt:
                found.add(rt[k + 2])
        if len(found) != 1:
            return None
        x = found.pop()
        w0 = norm(m.group(0))
        if len(x) < 3 or not x.isalpha() or lev(w0, x, 6) > max(2, len(w0) // 3):
            return None  # só troca por palavra parecida: o alinhamento acha o ponto, a semelhança confirma
        if OCR_MODE and (CUR_LANG or not all(t in dictionary() for t in x.split())):
            return None  # língua estrangeira por OCR: sem dicionário para desempatar ("corn" lido como "com")
        w = m.group(0)
        return x.upper() if w.isupper() and len(w) > 1 else x[:1].upper() + x[1:] if w[:1].isupper() else x

    # palavra partida em duas ("reconheci mento"): junta quando a junção está no PDF e uma das partes não está
    def join(seg: str) -> str:
        words = list(WORD.finditer(seg))
        for x, y in reversed(list(zip(words, words[1:]))):  # pares sobrepostos, do fim para o começo
            if seg[x.end():y.start()] != " ":
                continue
            a, b = x.group(0), y.group(0)
            pair = f" {norm(a)} {norm(b)} "
            if len(a) >= 3 and len(b) >= 3 and norm(a + b) in region and pair not in f" {REGION_TEXT_CUR} " \
                    and (not OCR_MODE or norm(a + b) in dictionary()):  # o OCR gruda palavras: só junta palavra que existe
                log.append(f"{a} {b} → {a + b}")
                seg = seg[:x.start()] + a + b + seg[y.end():]
        return seg

    # números: o mesmo par de palavras em volta, no PDF da questão, com outro número no meio ("a cada 10 km" × "a cada 20 km")
    def fix_numbers(seg: str) -> str:
        rt = re.findall(r"[a-zà-öø-ÿ]+|\d+(?:[.,]\d+)*", REGION_RAW_CUR)
        toks = list(re.finditer(r"[A-Za-zÀ-ÖØ-öø-ÿ]+|\d+(?:[.,]\d+)*", seg))
        for k in range(len(toks) - 2, 0, -1):
            t, a, b = toks[k].group(0), norm(toks[k - 1].group(0)), norm(toks[k + 1].group(0))
            if not t[0].isdigit() or a[0].isdigit() or b[0].isdigit() or len(a) < 3 or len(b) < 2:
                continue
            found = {rt[j + 1] for j in range(len(rt) - 2) if rt[j] == a and rt[j + 2] == b and rt[j + 1][0].isdigit()}
            if len(found) == 1 and t not in found:
                x = found.pop()
                if OCR_MODE:
                    problems.append(f"número difere do PDF (OCR): {a} {t} {b} × {x}")
                else:
                    log.append(f"{a} {t} {b} → {x} (número do PDF)")
                    seg = seg[:toks[k].start()] + x + seg[toks[k].end():]
        return seg

    # endereços (figuras e "Disponível em") ficam como estão
    parts = re.split(r"(!\[[^\]]*\]\([^)]+\)|https?://\S+|www\.\S+|\S+@\S+)", text)
    return "".join(pt if k % 2 else fix_numbers(WORD.sub(repl, join(pt))) for k, pt in enumerate(parts))


# ---------------------------------------------------------------- markdown → blocos do Resolve

MD_ESCAPE = re.compile(r"\\([\[\]\-*_()#.!+`|>~{}])")


def clean_inline(s: str) -> str:
    s = MD_ESCAPE.sub(r"\1", s.replace("**", "").replace("\u00a0", " "))  # "\[" e "\-" do markdown viram o caractere
    s = re.sub(r"(?<![\w*])_([^_\n]+)_(?!\w)", r"\1", s)
    s = re.sub(r"[ \t]+\n", "\n", s)
    return re.sub(r"[ \t]{2,}", " ", s).strip()


def to_blocks(md: str | None, prefix: str, figs: list[dict], problems: list[str]) -> list[dict]:
    blocks: list[dict] = []
    if not md:
        return blocks
    if re.search(r"\$[^$\n]+\$", md):
        problems.append("fórmula em LaTeX")
    for para in re.split(r"\n\s*\n", md.strip()):
        lines = [l for l in para.split("\n") if l.strip()]
        if not lines:
            continue
        if all(re.match(r"^\s*\|.*\|\s*$", l) for l in lines):
            rows = [[c.strip() for c in l.strip().strip("|").split("|")] for l in lines if not re.match(r"^\s*\|[\s:|-]+\|\s*$", l)]
            blocks.append({"id": f"{prefix}{len(blocks) + 1}", "type": "table", "text": "\n".join(" | ".join(clean_inline(c) for c in r) for r in rows)})
            continue
        imgs = IMG.findall(para)
        rest = IMG.sub("", para).strip()
        if imgs and rest:
            # figura no meio do texto (em geral uma fórmula desenhada): só aceita se a figura vier sozinha numa linha
            for l in lines:
                if IMG.search(l) and IMG.sub("", l).strip():
                    problems.append("figura no meio da frase")
                    break
        for l in lines if imgs else [para]:
            for u in IMG.findall(l):
                if "broken-image" in u:
                    problems.append("figura quebrada no enem-api")
                    continue
                fid = f"f{len(figs) + 1}"
                figs.append({"id": fid, "url": u})
                blocks.append({"id": f"{prefix}{len(blocks) + 1}", "type": "image", "asset_ref": fid})
            t = clean_inline(IMG.sub("", l))
            if not t:
                continue
            kind = "paragraph"
            if re.match(r"^(Disponível em|Acesso em|Fonte:|[A-ZÁÉÍÓÚ][^.]{0,60}\. Disponível)", t):
                kind = "source"
            elif re.fullmatch(r"\*\*[^*]{1,80}\*\*", l.strip()) or re.fullmatch(r"TEXTO\s+[IVX]+", t):
                kind = "heading"
            if blocks and blocks[-1]["type"] == kind == "paragraph" and not imgs:
                blocks[-1]["text"] += "\n" + t
            else:
                blocks.append({"id": f"{prefix}{len(blocks) + 1}", "type": kind, "text": t})
    return blocks


# ---------------------------------------------------------------- reflow: quebra de linha do PDF × verso

CITE = re.compile(r"^(Disponível em|Acesso em|Fonte:|[A-ZÁÉÍÓÚÂÊÔÃÕÇ][A-ZÁÉÍÓÚÂÊÔÃÕÇ'’ -]{1,40}, [A-ZÁÉÍÓÚ][^\n]{0,200}$)")


ITEM = re.compile(r"^([*•–-]\s|[a-zA-Z]\)\s|[IVX]+[.)–-]\s|\d+[.)]\s)")


def _is_prose(lines: list[str]) -> bool:
    """Linhas cortadas pela largura da coluna (prosa) têm comprimento parecido; verso varia e costuma ser curto."""
    body = [l for l in lines[:-1] if l.strip()]
    if len(body) == 1:
        return len(body[0]) >= 40 and not re.search(r"[.!?:;]$", body[0].strip())
    if len(body) < 2:
        return False
    lens = sorted(len(l) for l in body)
    med = lens[len(lens) // 2]
    punct = sum(1 for l in body if re.search(r"[.,;:!?»”\"]$", l.strip()))
    return med >= 30 and sum(1 for n in lens if n >= 0.7 * lens[-1]) >= 0.6 * len(lens) and punct < 0.5 * len(body)


def reflow_text(text: str) -> tuple[str, str | None]:
    """(texto, fonte): junta as linhas de prosa em parágrafo corrido e separa a referência do fim ("SOBRENOME, X. ...")."""
    lines = text.split("\n")
    src = None
    for k, l in enumerate(lines):
        if k > 0 and CITE.match(l.strip()):
            src = " ".join(x.strip() for x in lines[k:])
            lines = lines[:k]
            break
    if len(lines) > 1 and _is_prose(lines):
        full = max(len(l) for l in lines[:-1])
        out = lines[0].strip()
        for prev, l in zip(lines, lines[1:]):
            l = l.strip()
            if ITEM.match(l) or (prev.strip().isupper() and len(prev.strip()) < 40):
                out += "\n" + l  # item de lista ou título: a quebra é do texto
            elif re.search(r"[.!?:”\"]$", prev.strip()) and len(prev) < 0.75 * full:
                out += "\n" + l  # fim de parágrafo: linha curta terminada em fim de frase
            elif out.endswith("-") and l[:1].islower():
                joined = re.findall(r"[A-Za-zÀ-ÿ]+-$", out)
                w = (joined[-1][:-1] if joined else "") + (WORD.findall(l)[:1] or [""])[0]
                out = out[:-1] + l if norm(w) in dictionary() else out + l
            else:
                out += " " + l
        text = out
    else:
        text = "\n".join(lines)
    return text, src


def reflow_blocks(blocks: list[dict]) -> list[dict]:
    out: list[dict] = []
    for b in blocks:
        if b.get("text") and MD_ESCAPE.search(b["text"]):
            b = {**b, "text": MD_ESCAPE.sub(r"\1", b["text"])}
        if b.get("type") == "paragraph" and re.search(r"(^|\n)\* ", b.get("text") or ""):
            b = {**b, "text": re.sub(r"(^|\n)\* ", r"\1• ", b["text"])}  # marcador de lista do markdown
        if b.get("type") in ("paragraph", "source") and "\n" in (b.get("text") or ""):
            t, src = reflow_text(b["text"])
            if t.strip():
                out.append({**b, "text": t})
            if src:
                out.append({"id": (b["id"] + "f")[:24], "type": "source", "text": src})
        else:
            out.append(b)
    return out


# ---------------------------------------------------------------- microdados: prova azul e gabarito

def inep_keys(year: int, answers: dict[tuple[int, str], str]) -> tuple[dict, dict]:
    """{(posição, língua): (gabarito, co_item)} da prova azul de cada área, achada pela sequência de gabaritos."""
    zf = zipfile.ZipFile(INEP / f"microdados_enem_{year}.zip")
    name = next(n for n in zf.namelist() if n.upper().endswith(f"ITENS_PROVA_{year}.CSV"))
    rows = list(csv.DictReader(io.TextIOWrapper(zf.open(name), encoding="latin1"), delimiter=";"))
    from tri_inep import normalize_positions
    rows = normalize_positions(rows, year)  # posição dos microdados → posição no caderno
    by = defaultdict(list)
    for r in rows:
        if r["IN_ITEM_ADAPTADO"] != "1":
            by[r["CO_PROVA"]].append(r)
    lang = {"0": "ingles", "1": "espanhol", "": "-"}
    keys, chosen = {}, {}
    for area in ("LC", "CH", "CN", "MT"):
        best = None
        for cp, rs in by.items():
            if rs[0]["SG_AREA"] != area or rs[0]["TX_COR"].upper() != "AZUL":
                continue
            ok = sum(answers.get((int(r["CO_POSICAO"]), lang[r["TP_LINGUA"]])) == r["TX_GABARITO"] for r in rs)
            if best is None or ok > best[0]:
                best = (ok, cp, len(rs))
        if not best or best[0] < 0.9 * best[2] - 5:
            raise SystemExit(f"{area}: nenhuma prova azul bate com o gabarito do enem-api ({best})")
        chosen[area] = {"co_prova": best[1], "batem": best[0], "itens": best[2]}
        for r in by[best[1]]:
            keys[(int(r["CO_POSICAO"]), lang[r["TP_LINGUA"]])] = (r["TX_GABARITO"], r["CO_ITEM"])
    return keys, chosen


# ---------------------------------------------------------------- principal

def main() -> int:
    year, out_json = int(sys.argv[1]), Path(sys.argv[2])
    base = ROOT / "raw" / "enemapi" / str(year)
    work = base / "carga"
    (work / "figs").mkdir(parents=True, exist_ok=True)
    man = json.loads((REPO / "data" / "manifests" / f"enem-{year}.json").read_text())
    pdfs = {(int(f["day_code"][1]), f["booklet"]): f for f in man["files"] if f["kind"] == "prova"}
    idx, rtext, rraw, ocr = {}, {}, {}, {}
    for k, f in pdfs.items():
        REGION_TEXT.clear()
        REGION_RAW.clear()
        OCR_USED.clear()
        idx[k] = pdf_index(ROOT / "raw" / f"enem-{year}" / f["file"])
        rtext[k] = dict(REGION_TEXT)
        rraw[k] = dict(REGION_RAW)
        ocr[k] = {int(re.search(r"-p(\d+)$", x).group(1)) for x in OCR_USED}  # páginas lidas por OCR

    raw = {}
    for d in sorted((base / "questions").iterdir()):
        q = json.loads((d / "details.json").read_text())
        raw[(q["index"], q["language"] or "-")] = q
    answers = {k: q["correctAlternative"] for k, q in raw.items()}
    keys, chosen = inep_keys(year, answers)

    out, held, fixes = [], [], {}
    for (pos, lang), q in sorted(raw.items()):
        day = 1 if pos <= 90 else 2
        bk = 1 if day == 1 else 7
        vocab, page_of, size, regs = idx[(day, bk)]
        region = regs.get(pos, set())
        global REGION_TEXT_CUR, REGION_RAW_CUR, OCR_MODE, CUR_LANG
        CUR_LANG = None if lang == "-" else lang
        REGION_TEXT_CUR = rtext[(day, bk)].get(pos, "")
        REGION_RAW_CUR = rraw[(day, bk)].get(pos, "")
        # página da questão lida por OCR; sem cabeçalho achado, vale o caderno quando ele foi quase todo por OCR
        OCR_MODE = page_of.get(pos, 0) in ocr[(day, bk)] or (pos not in page_of and len(ocr[(day, bk)]) > 10)
        problems: list[str] = []
        log: list[str] = []
        key = keys.get((pos, lang))
        if not key:
            problems.append("posição ausente nos microdados")
        elif key[0] in ("X", "*"):
            problems.append("anulada pelo Inep")
        elif key[0] != q["correctAlternative"]:
            problems.append(f"gabarito diverge: enem-api {q['correctAlternative']}, Inep {key[0]}")
        figs: list[dict] = []
        stim = to_blocks(fix_text(q["context"] or "", vocab, log, problems, region), "s", figs, problems)
        cmd = to_blocks(fix_text(q["alternativesIntroduction"] or "", vocab, log, problems, region), "c", figs, problems)
        stim, cmd = reflow_blocks(stim), reflow_blocks(cmd)
        # comando com linha que termina em preposição e frase nova em seguida: falta algo (fórmula não transcrita)
        cmd_lines = [l.strip() for b in cmd if b.get("type") == "paragraph" for l in (b.get("text") or "").split("\n")]
        for a, b2 in zip(cmd_lines, cmd_lines[1:]):
            if re.search(r"\b(para|por|de|do|da|com|em|é|igual a|vale)$", a) and b2[:1].isupper():
                problems.append(f"comando cortado (falta fórmula?): …{a[-40:]}")
                break
        if not cmd:
            problems.append("sem comando")
        alts = {}
        alist = sorted(q["alternatives"], key=lambda a: a["letter"])
        if [a["letter"] for a in alist] != list(LETTERS):
            problems.append("alternativas fora de A–E")
        for a in alist:
            md = fix_text(a["text"] or "", vocab, log, problems, region)
            if a.get("file"):
                md = (md + "\n\n" if md else "") + f"![]({a['file']})"
            alts[a["letter"]] = reflow_blocks(to_blocks(md, f"{a['letter'].lower()}", figs, problems))
            if not alts[a["letter"]]:
                problems.append(f"alternativa {a['letter']} vazia")
        # a mesma regra do banco (private.text_is_safe): marcação, endereço perigoso ou caractere de controle retém a questão
        for b in stim + cmd + [x for v in alts.values() for x in v]:
            t = b.get("text") or ""
            if UNSAFE.search(t) or UNSAFE_CI.search(t):
                problems.append("texto com marcação ou caractere inválido (fórmula quebrada?)")
                break
        # figuras: PNG local, sha256 do PNG
        for f in figs:
            rel = f["url"].split("enem.dev/", 1)[-1]
            src = base / "files" / rel
            if not src.exists():
                problems.append(f"figura não baixada: {rel}")
                continue
            im = Image.open(src)
            im = im.convert("RGBA") if im.mode in ("P", "LA", "RGBA") else im.convert("RGB")
            buf = io.BytesIO()
            im.save(buf, "PNG", optimize=True)
            png = buf.getvalue()
            f.update(sha=hashlib.sha256(png).hexdigest(), w=im.width, h=im.height)
            (work / "figs" / f"{f['sha']}.png").write_bytes(png)
            del f["url"]
        # enunciado faltando: o enem-api não tem texto (vazio ou só imagem) e o PDF tem bem mais palavras que o texto e o OCR das figuras
        if lang == "-":
            stim_words = len(WORD.findall(" ".join(b.get("text") or "" for b in stim if b["type"] in ("paragraph", "heading", "table"))))
            api_words = len(WORD.findall(" ".join(b.get("text") or "" for b in stim + cmd + [x for v in alts.values() for x in v])))
            gap = len(REGION_TEXT_CUR.split()) - api_words
            if stim_words < 15 and gap > 40 and figure_words(figs) < 0.5 * gap:
                problems.append("enunciado faltando no enem-api (o PDF tem o texto)")
        rec = {"day": day, "booklet": bk, "position": pos, "lang": None if lang == "-" else lang, "area": area_of(pos, year),
               "answer": q["correctAlternative"], "co_item": key[1] if key else None, "page": page_of.get(pos, 1),
               "page_size": size, "stimulus": stim, "command": cmd, "alternatives": alts, "figures": figs}
        if log:
            fixes[f"{pos}{'-' + lang if lang != '-' else ''}"] = log
        # só o gabarito do enem-api diverge e o texto bate com o PDF naquela posição: vale o gabarito oficial do Inep
        if problems and all(x.startswith("gabarito diverge") for x in problems) and key and key[0] in LETTERS:
            log.append(f"gabarito do enem-api {q['correctAlternative']} trocado pelo oficial do Inep {key[0]}")
            fixes[f"{pos}{'-' + lang if lang != '-' else ''}"] = log
            rec["answer"] = key[0]
            problems = []
        if problems:
            held.append({"position": pos, "lang": rec["lang"], "problems": sorted(set(problems))})
        else:
            out.append(rec)

    lp = language_positions(year)
    expected = {(p, "-") for p in range(1, 181) if p not in lp} | {(p, l) for p in lp for l in ("ingles", "espanhol")}
    missing = sorted(expected - set(raw))
    report = {"ano": year, "fonte": "https://github.com/yunger7/enem-api (public/<ano>)", "provas_inep": chosen,
              "prontas": len(out), "retidas": held, "ausentes_no_enem_api": [f"{p} {l}" for p, l in missing], "correcoes_automaticas": fixes}
    (REPO / "data" / "editorial" / f"enem-{year}-enemapi-relatorio.json").write_text(json.dumps(report, ensure_ascii=False, indent=1))

    carga = {"year": year, "note": f"Enem {year}, caderno azul: texto do enem-api conferido por código (gabarito do Inep, palavras do PDF oficial)",
             "questions": out}
    out_json.write_text(json.dumps(carga, ensure_ascii=False, separators=(",", ":")))
    print(json.dumps({k: v for k, v in report.items() if k != "correcoes_automaticas"}, ensure_ascii=False, indent=1))
    print("correções automáticas em", len(fixes), "questões;", sum(len(v) for v in fixes.values()), "palavras")
    return 0


if __name__ == "__main__":
    sys.exit(main())
