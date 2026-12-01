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


def area_of(pos: int) -> str:
    return "LC" if pos <= 45 else "CH" if pos <= 90 else "CN" if pos <= 135 else "MT"


def norm(w: str) -> str:
    return unicodedata.normalize("NFC", w).lower()


# ---------------------------------------------------------------- PDF oficial: vocabulário e página da questão

REGION_TEXT: dict[int, str] = {}  # texto da questão no PDF (palavras normalizadas), do caderno em processamento


def regions(full: str) -> dict[int, set[str]]:
    """Palavras do PDF por questão: do cabeçalho "QUESTÃO n" até o próximo (as de língua aparecem duas vezes)."""
    heads = [(m.start(), int(m.group(1))) for m in re.finditer(r"QUEST[ÃA]O\s+(\d{1,3})", full)]
    out: dict[int, set[str]] = defaultdict(set)
    for k, (start, n) in enumerate(heads):
        end = heads[k + 1][0] if k + 1 < len(heads) else len(full)
        seg = full[start:end]
        out[n] |= {norm(w) for w in WORD.findall(seg)} | {norm(w) for w in WORD.findall(re.sub(r"-\s*\n\s*", "", seg))}
        REGION_TEXT[n] = REGION_TEXT.get(n, "") + " " + " ".join(norm(w) for w in WORD.findall(re.sub(r"-\s*\n\s*", "", seg)))
    return out


def pdf_index(path: Path) -> tuple[set[str], dict[int, int], tuple[float, float], dict[int, set[str]]]:
    words: set[str] = set()
    page_of: dict[int, int] = {}
    texts: list[str] = []
    with pdfplumber.open(path) as pdf:
        size = (float(pdf.pages[1].width), float(pdf.pages[1].height))
        for i, p in enumerate(pdf.pages, start=1):
            t = p.extract_text(keep_blank_chars=False) or ""
            words |= {norm(w) for w in WORD.findall(t)}
            words |= {norm(w) for w in WORD.findall(re.sub(r"-\s*\n\s*", "", t))}  # palavra partida no fim da linha
            for m in re.finditer(r"QUEST[ÃA]O\s+(\d{1,3})", t):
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


def fix_text(text: str, vocab: set[str], log: list[str], problems: list[str], region: set[str] = frozenset()) -> str:
    text = text.translate(CYR)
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
        acc = accent_fix(w, plain)
        if acc and acc != w:
            log.append(f"{w} → {acc}")
            return acc
        near = nearest(w, region)
        if near and norm(near) != norm(w):
            log.append(f"{w} → {near} (PDF da questão)")
            return near
        parts = split_known(w, region or vocab) if len(w) >= 6 else None
        if parts:
            log.append(f"{w} → {' '.join(parts)}")
            return " ".join(parts)
        problems.append(f"palavra fora do PDF: {w}")
        return w

    # palavra partida em duas ("reconheci mento"): junta quando a junção está no PDF e uma das partes não está
    def join(seg: str) -> str:
        words = list(WORD.finditer(seg))
        for x, y in reversed(list(zip(words, words[1:]))):  # pares sobrepostos, do fim para o começo
            if seg[x.end():y.start()] != " ":
                continue
            a, b = x.group(0), y.group(0)
            pair = f" {norm(a)} {norm(b)} "
            if len(a) >= 3 and len(b) >= 3 and norm(a + b) in region and pair not in f" {REGION_TEXT_CUR} ":
                log.append(f"{a} {b} → {a + b}")
                seg = seg[:x.start()] + a + b + seg[y.end():]
        return seg

    # endereços (figuras e "Disponível em") ficam como estão
    parts = re.split(r"(!\[[^\]]*\]\([^)]+\)|https?://\S+|www\.\S+|\S+@\S+)", text)
    return "".join(pt if k % 2 else WORD.sub(repl, join(pt)) for k, pt in enumerate(parts))


# ---------------------------------------------------------------- markdown → blocos do Resolve

def clean_inline(s: str) -> str:
    s = s.replace("**", "")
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


# ---------------------------------------------------------------- microdados: prova azul e gabarito

def inep_keys(year: int, answers: dict[tuple[int, str], str]) -> tuple[dict, dict]:
    """{(posição, língua): (gabarito, co_item)} da prova azul de cada área, achada pela sequência de gabaritos."""
    zf = zipfile.ZipFile(INEP / f"microdados_enem_{year}.zip")
    name = next(n for n in zf.namelist() if n.upper().endswith(f"ITENS_PROVA_{year}.CSV"))
    rows = list(csv.DictReader(io.TextIOWrapper(zf.open(name), encoding="latin1"), delimiter=";"))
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
    idx, rtext = {}, {}
    for k, f in pdfs.items():
        REGION_TEXT.clear()
        idx[k] = pdf_index(ROOT / "raw" / f"enem-{year}" / f["file"])
        rtext[k] = dict(REGION_TEXT)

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
        global REGION_TEXT_CUR
        REGION_TEXT_CUR = rtext[(day, bk)].get(pos, "")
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
            alts[a["letter"]] = to_blocks(md, f"{a['letter'].lower()}", figs, problems)
            if not alts[a["letter"]]:
                problems.append(f"alternativa {a['letter']} vazia")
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
        rec = {"day": day, "booklet": bk, "position": pos, "lang": None if lang == "-" else lang, "area": area_of(pos),
               "answer": q["correctAlternative"], "co_item": key[1] if key else None, "page": page_of.get(pos, 1),
               "page_size": size, "stimulus": stim, "command": cmd, "alternatives": alts, "figures": figs}
        if log:
            fixes[f"{pos}{'-' + lang if lang != '-' else ''}"] = log
        if problems:
            held.append({"position": pos, "lang": rec["lang"], "problems": sorted(set(problems))})
        else:
            out.append(rec)

    expected = {(p, "-") for p in range(6, 181)} | {(p, l) for p in range(1, 6) for l in ("ingles", "espanhol")}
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
