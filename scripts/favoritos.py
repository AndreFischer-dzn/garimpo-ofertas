#!/usr/bin/env python3
"""Swipe file de ofertas para ESTUDO.

Guarda em ./garimpo/favoritos.json só referências: página, links da Biblioteca, sinais e nota sua.
Não guarda criativo nem copy completa: o objetivo é lembrar o que olhar de novo, não reutilizar.

  python favoritos.py add-rank <pasta-da-mineracao> <rank> [--tags "croche,x1"] [--nota "..."]
  python favoritos.py add --json '{"pagina":"...","biblioteca_anunciante":"..."}' [--tags ...]
  python favoritos.py listar [--tag croche] [--busca receita]
  python favoritos.py remover <id>
"""
import argparse, json, sys, time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from comum import PASTA_TRABALHO, configurar_saida  # noqa: E402

ARQ = PASTA_TRABALHO / "favoritos.json"
CAMPOS = ("rank", "oferta", "paginas", "dominio", "temperatura", "score", "anuncios_estimados", "dias_no_ar",
          "precos", "checkout", "tipo_landing", "landing", "biblioteca_anunciante", "biblioteca_busca", "x1")


def _ler():
    if ARQ.exists():
        try:
            return json.loads(ARQ.read_text(encoding="utf-8"))
        except Exception:
            return []
    return []


def _gravar(d):
    ARQ.parent.mkdir(parents=True, exist_ok=True)
    ARQ.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")


def _chave(f):
    return str(f.get("biblioteca_anunciante") or f.get("landing") or f.get("oferta") or f.get("paginas") or "")


def _adicionar(favs, item, tags, nota):
    if any(_chave(f) == _chave(item) for f in favs):
        print("JA_SALVO"); return
    item["id"] = str(int(time.time() * 1000))[-9:]
    item["tags"] = [t.strip() for t in tags.split(",") if t.strip()]
    if nota:
        item["nota"] = nota
    item["quando"] = time.strftime("%Y-%m-%d")
    favs.append(item); _gravar(favs)
    print(f"SALVO: {item['id']} · {item.get('paginas') or item.get('pagina', '')}")


def main():
    configurar_saida()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("add-rank"); r.add_argument("pasta"); r.add_argument("rank", type=int)
    r.add_argument("--tags", default=""); r.add_argument("--nota", default="")
    a = sub.add_parser("add"); a.add_argument("--json", required=True); a.add_argument("--tags", default="")
    a.add_argument("--nota", default="")
    l = sub.add_parser("listar"); l.add_argument("--tag", default=""); l.add_argument("--busca", default="")
    x = sub.add_parser("remover"); x.add_argument("id")
    args = ap.parse_args()
    favs = _ler()
    if args.cmd == "add-rank":
        arq = Path(args.pasta) / "ofertas.json"
        if not arq.exists():
            sys.exit(f"Não achei {arq}")
        linhas = json.loads(arq.read_text(encoding="utf-8"))
        linha = next((o for o in linhas if o.get("rank") == args.rank), None)
        if not linha:
            sys.exit(f"Rank {args.rank} não existe nessa mineração ({len(linhas)} ofertas).")
        item = {k: linha[k] for k in CAMPOS if k in linha}
        item["mineracao"] = Path(args.pasta).name
        _adicionar(favs, item, args.tags, args.nota)
    elif args.cmd == "add":
        try:
            item = json.loads(args.json)
        except Exception as e:
            sys.exit(f"JSON inválido: {e}")
        _adicionar(favs, item, args.tags, args.nota)
    elif args.cmd == "listar":
        res = favs
        if args.tag:
            res = [f for f in res if args.tag.lower() in [t.lower() for t in f.get("tags", [])]]
        if args.busca:
            b = args.busca.lower()
            res = [f for f in res if b in json.dumps(f, ensure_ascii=False).lower()]
        print(f"TOTAL: {len(res)}")
        print(json.dumps(res, ensure_ascii=False, indent=1))
    elif args.cmd == "remover":
        n = len(favs); favs = [f for f in favs if f.get("id") != args.id]
        _gravar(favs)
        print("REMOVIDO" if len(favs) < n else "NAO_ENCONTRADO")


if __name__ == "__main__":
    main()
