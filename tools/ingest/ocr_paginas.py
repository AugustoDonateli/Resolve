"""OCR antecipado das páginas sem texto legível de uma ou mais edições (cache em raw/ocr), em paralelo.
Uso: OMP_THREAD_LIMIT=1 python ocr_paginas.py 2018 2017 ...   (uma thread por tesseract evita sobrecarga)"""
import json, sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import os
import pdfplumber
import importar_enemapi as m


def one(job):
    path, n = job
    with pdfplumber.open(path) as pdf:
        m.page_text(pdf.pages[n - 1])
    return path, n


def main():
    jobs = []
    for y in sys.argv[1:]:
        man = json.loads((m.REPO / "data" / "manifests" / f"enem-{y}.json").read_text())
        for f in man["files"]:
            if f["kind"] != "prova":
                continue
            path = str(m.ROOT / "raw" / f"enem-{y}" / f["file"])
            with pdfplumber.open(path) as pdf:
                jobs += [(path, k) for k in range(1, len(pdf.pages) + 1)]
    with ProcessPoolExecutor(os.cpu_count()) as ex:
        for i, _ in enumerate(ex.map(one, jobs), 1):
            if i % 20 == 0:
                print(i, "de", len(jobs), flush=True)
    print("pronto", len(jobs))


if __name__ == "__main__":
    main()
