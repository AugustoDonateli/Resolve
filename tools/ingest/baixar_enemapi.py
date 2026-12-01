"""Baixa uma edição do repositório público yunger7/enem-api (texto pronto das questões e figuras).

Uso: python baixar_enemapi.py 2023   → raw/enemapi/<ano>/questions/<pasta>/details.json e as figuras.
Só leitura de arquivos estáticos (raw.githubusercontent.com); a API e o site enem.dev ficam de fora.
"""
import json, sys, urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

BASE = "https://raw.githubusercontent.com/yunger7/enem-api/main/public"
ROOT = Path(__file__).resolve().parent


def get(url: str) -> bytes:
    for i in range(4):
        try:
            with urllib.request.urlopen(url, timeout=60) as r:
                return r.read()
        except Exception:
            if i == 3:
                raise
    raise RuntimeError(url)


def folder(q: dict) -> str:
    return f"{q['index']}-{q['language']}" if q.get("language") else str(q["index"])


def main() -> int:
    year = sys.argv[1]
    out = ROOT / "raw" / "enemapi" / year
    (out / "questions").mkdir(parents=True, exist_ok=True)
    details = json.loads(get(f"{BASE}/{year}/details.json"))
    (out / "details.json").write_text(json.dumps(details, ensure_ascii=False, indent=1))

    def one(q):
        d = out / "questions" / folder(q)
        d.mkdir(exist_ok=True)
        data = json.loads(get(f"{BASE}/{year}/questions/{folder(q)}/details.json"))
        (d / "details.json").write_text(json.dumps(data, ensure_ascii=False, indent=1))
        urls = list(data.get("files") or []) + [a["file"] for a in data["alternatives"] if a.get("file")]
        got = 0
        for u in urls:
            if "enem.dev/" not in u or "broken-image" in u:
                continue
            rel = u.split("enem.dev/", 1)[1]
            dest = out / "files" / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            if not dest.exists():
                dest.write_bytes(get(f"{BASE}/{rel}"))
            got += 1
        return got

    with ThreadPoolExecutor(8) as ex:
        figs = sum(ex.map(one, details["questions"]))
    print(f"{year}: {len(details['questions'])} questões, {figs} figuras")
    return 0


if __name__ == "__main__":
    sys.exit(main())
