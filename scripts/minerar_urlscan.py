#!/usr/bin/env python3
"""Garimpo pelo urlscan.io: páginas novas ligadas a checkouts de infoproduto e a rastreadores de tráfego pago.

Usa só a busca pública do urlscan.io (https://urlscan.io/docs/search/). Não abre as páginas: lê o que o
urlscan já registrou (endereço, título, data, idade do domínio e o print). Três buscas, todas com data:

  rastreador  páginas que carregam um rastreador de tráfego pago (UTMify) -> quem está rodando anúncio
  checkout    páginas que carregam algo dos checkouts (widget/script Hotmart, Kiwify, Cakto...)
  produto     as próprias páginas de checkout escaneadas -> o título é o nome do produto

Limites: sem chave, o urlscan permite ~30 buscas por minuto. O script faz no máximo uma a cada
--pausa segundos, respeita o aviso de limite e para em --limite resultados por busca.
Chave opcional (mais cota): variável URLSCAN_API_KEY.

Exemplos:
  python minerar_urlscan.py --dias 14
  python minerar_urlscan.py --dias 30 --nicho culinaria --nicho artesanato
  python minerar_urlscan.py --busca produto --palavra receitas --dias 30
  python minerar_urlscan.py --consulta 'domain:pay.kiwify.com.br AND page.title:croche'   # avançado
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlencode

sys.path.insert(0, str(Path(__file__).resolve().parent))
from comum import (PASTA_TRABALHO, carregar_nichos, carregar_sinais, checkout, configurar_saida, dominio,  # noqa: E402
                   limpar_link, nichos_do_texto, salvar_json, sem_acento, slug, url_busca)

API = "https://urlscan.io/api/v1/search/"
UA_URLSCAN = "garimpo-ofertas/1.1 (skill local de pesquisa de mercado)"

RASTREADORES = ["utmify.com.br"]
CHECKOUTS = ["pay.kiwify.com.br", "pay.hotmart.com", "pay.cakto.com.br", "chk.eduzz.com", "sun.eduzz.com",
             "checkout.perfectpay.com.br", "payment.ticto.app", "checkout.ticto.app", "app.monetizze.com.br",
             "payfast.greenn.com.br", "pay.kirvano.com", "lastlink.com", "pay.braip.com"]
# domínio de página que nunca é oferta
IGNORAR = {"utmify.com.br", "google.com", "facebook.com", "instagram.com", "youtube.com", "tiktok.com", "wa.me",
           "whatsapp.com", "linktr.ee", "urlscan.io", "hotmart.com", "kiwify.com.br", "cakto.com.br", "eduzz.com",
           "localhost", "github.com", "vercel.com", "lovable.dev", "bing.com", "microsoft.com", "apple.com"}
PALAVRAS_SEM_OFERTA = ["login", "entrar", "dashboard", "painel", "404", "not found", "could not be found",
                       "pagina nao encontrada", "just a moment", "um momento", "attention required", "access denied",
                       "suspended", "error", "erro", "lovable app", "vite + react", "react app", "index of",
                       "nur einen moment", "un momento", "checking your browser", "redirecting", "carregando"]
TITULOS_GENERICOS = {"hotmart", "kiwify", "cakto", "eduzz", "greenn", "kirvano", "ticto", "monetizze", "braip",
                     "perfect pay", "perfectpay", "lastlink", "checkout", "pagamento", "pay", "home", "inicio"}


def log(*a):
    print(*a, file=sys.stderr, flush=True)


def _ou(campo, valores):
    return f"{campo}:(" + " OR ".join(valores) + ")"


def consultas_padrao(tipos, dias, palavras):
    titulo = ""
    if palavras:
        titulo = " AND (" + " OR ".join(f"page.title:{p}" for p in palavras) + ")"
    out = {}
    if "rastreador" in tipos:
        out["rastreador"] = f"{_ou('domain', RASTREADORES)} AND NOT {_ou('page.domain', RASTREADORES)} AND date:>now-{dias}d{titulo}"
    if "checkout" in tipos:
        apex = sorted({".".join(c.split(".")[-3:]) if c.endswith(".com.br") else ".".join(c.split(".")[-2:])
                       for c in CHECKOUTS})
        out["checkout"] = f"{_ou('domain', CHECKOUTS)} AND NOT {_ou('page.apexDomain', apex)} AND date:>now-{dias}d{titulo}"
    if "produto" in tipos:
        out["produto"] = f"{_ou('page.domain', CHECKOUTS)} AND date:>now-{dias}d{titulo}"
    return out


class Urlscan:
    def __init__(self, pausa, chave=""):
        self.pausa = pausa
        self.chave = chave
        self._ultima = 0.0
        self.chamadas = 0

    def _get(self, params):
        espera = self.pausa - (time.time() - self._ultima)
        if espera > 0:
            time.sleep(espera)
        headers = {"User-Agent": UA_URLSCAN, "Accept": "application/json"}
        if self.chave:
            headers["API-Key"] = self.chave
        req = urllib.request.Request(API + "?" + urlencode(params), headers=headers)
        for tentativa in range(2):
            self._ultima = time.time()
            self.chamadas += 1
            try:
                with urllib.request.urlopen(req, timeout=40) as r:
                    return json.loads(r.read().decode("utf-8")), ""
            except urllib.error.HTTPError as e:
                if e.code == 429 and tentativa == 0:
                    pausa = int(e.headers.get("X-Rate-Limit-Reset-After") or 60)
                    if pausa > 90:
                        return None, f"LIMITE: o urlscan.io pediu {pausa}s de pausa. Tente mais tarde ou use URLSCAN_API_KEY."
                    log(f"   limite do urlscan: aguardando {pausa}s")
                    time.sleep(pausa + 1)
                    continue
                corpo = e.read().decode("utf-8", "replace")[:200]
                return None, f"ERRO_URLSCAN HTTP {e.code}: {corpo}"
            except (urllib.error.URLError, TimeoutError) as e:
                return None, f"SEM_CONEXAO: {e}"
        return None, "LIMITE: o urlscan.io continuou limitando."

    def buscar(self, q, limite):
        resultados, depois, aviso = [], None, ""
        while len(resultados) < limite:
            params = {"q": q, "size": min(100, limite - len(resultados))}
            if depois:
                params["search_after"] = depois
            dados, aviso = self._get(params)
            if dados is None:
                break
            lote = dados.get("results") or []
            resultados += lote
            if not lote or not dados.get("has_more"):
                break
            depois = ",".join(str(x) for x in lote[-1].get("sort", []))
            if not depois:
                break
        return resultados, aviso


def parece_sem_oferta(titulo):
    t = sem_acento(titulo).strip()
    return not t or t in TITULOS_GENERICOS or any(p in t for p in PALAVRAS_SEM_OFERTA)


def agrupar(tipo, resultados, sinais, nichos, filtro_nichos):
    grupos = defaultdict(list)
    for r in resultados:
        page, task = r.get("page") or {}, r.get("task") or {}
        url = page.get("url") or task.get("url") or ""
        host = dominio(url)
        if not host:
            continue
        if tipo == "produto":
            chave = limpar_link(url).split("?")[0].rstrip("/")  # um link de checkout = um produto
        else:
            if any(host == i or host.endswith("." + i) for i in IGNORAR):
                continue
            chave = host
        grupos[chave].append(r)

    linhas = []
    agora = datetime.now(timezone.utc)
    for chave, rs in grupos.items():
        rs.sort(key=lambda x: (x.get("task") or {}).get("time", ""), reverse=True)
        recente = rs[0]
        page, task = recente.get("page") or {}, recente.get("task") or {}
        titulos = list(dict.fromkeys((x.get("page") or {}).get("title", "").strip() for x in rs if (x.get("page") or {}).get("title")))
        titulo = next((t for t in titulos if not parece_sem_oferta(t)), titulos[0] if titulos else "")
        if parece_sem_oferta(titulo):
            continue
        texto = " ".join(titulos) + " " + chave
        nichos_achados = nichos_do_texto(texto, nichos)
        if filtro_nichos and not set(nichos_achados) & set(filtro_nichos):
            continue
        datas = sorted({(x.get("task") or {}).get("time", "")[:10] for x in rs})
        idade = page.get("domainAgeDays")
        idade_apex = page.get("apexDomainAgeDays")
        url = limpar_link(page.get("url") or task.get("url") or "")
        info = [t for t in sinais.get("infoproduto", []) if t in sem_acento(texto)][:4]
        plat = checkout(url, sinais) or checkout(" ".join((x.get("page") or {}).get("url", "") for x in rs), sinais)
        try:
            ultimo = datetime.fromisoformat(task.get("time", "").replace("Z", "+00:00"))
            horas = int((agora - ultimo).total_seconds() // 3600)
        except ValueError:
            horas = None
        compartilhado = any(dominio(url) == c or dominio(url).endswith("." + c)
                            for c in sinais.get("dominios_compartilhados", []))
        if not isinstance(idade, int) or idade <= 0 or compartilhado:
            idade = None  # 0 = o urlscan não sabe; em vercel/netlify a idade é do domínio raiz
        nova = idade is not None and idade <= 60
        pontos = len(rs) * 2 + len(datas) * 3 + (8 if nova else 0) + 3 * len(info) + (4 if nichos_achados else 0)
        linhas.append({
            "tipo": tipo,
            "chave": chave,
            "titulo": titulo[:120],
            "outros_titulos": titulos[1:4],
            "dominio": dominio(url),
            "url": url,
            "scans": len(rs),
            "dias_com_scan": len(datas),
            "primeiro_scan": datas[0] if datas else "",
            "ultimo_scan": task.get("time", "")[:16].replace("T", " "),
            "horas_desde_ultimo": horas,
            "idade_dominio_dias": idade if idade is not None else "",
            "idade_dominio_raiz_dias": idade_apex if idade_apex is not None else "",
            "hospedagem_compartilhada": compartilhado,
            "dominio_novo": nova,
            "plataforma": plat,
            "nichos": nichos_achados,
            "sinais_infoproduto": info,
            "pontos": pontos,
            "urlscan": f"https://urlscan.io/result/{recente.get('_id') or task.get('uuid')}/",
            "print": recente.get("screenshot", ""),
            "buscar_na_biblioteca": url_busca(chave if tipo != "produto" else titulo[:60]),
        })
    linhas.sort(key=lambda x: x["pontos"], reverse=True)
    return linhas


ROTULO = {"rastreador": "Páginas com rastreador de tráfego pago (UTMify)",
          "checkout": "Páginas que carregam checkout de infoproduto",
          "produto": "Páginas de checkout escaneadas (título = produto)",
          "consulta": "Consulta livre"}


def escrever(pasta, blocos, avisos, args):
    pasta.mkdir(parents=True, exist_ok=True)
    salvar_json(pasta / "urlscan.json", blocos)
    md = [f"# Garimpo urlscan.io — {datetime.now():%d/%m/%Y %H:%M}", "",
          f"Período: últimos {args.dias} dias · nichos: {', '.join(args.nicho) or 'todos'} · "
          f"palavras: {', '.join(args.palavra) or '—'}", "",
          "> O urlscan mostra páginas que **alguém escaneou** (usuários, ferramentas de segurança, curiosos). "
          "Muitos scans em dias diferentes e domínio novo indicam página com tráfego agora. "
          "Confirme sempre na Biblioteca de Anúncios (coluna Biblioteca).", ""]
    for a in avisos:
        md += [f"> ⚠️ {a}", ""]
    for tipo, linhas in blocos.items():
        md += [f"## {ROTULO.get(tipo, tipo)} ({len(linhas)})", "",
               "| # | Página / produto | Domínio | Scans | Dias c/ scan | Idade do domínio | Último scan | Plataforma | Nicho | Biblioteca | urlscan |",
               "|---|---|---|---|---|---|---|---|---|---|---|"]
        for i, r in enumerate(linhas[:30], 1):
            idade = f"{r['idade_dominio_dias']} d" if r["idade_dominio_dias"] != "" else "—"
            if r["dominio_novo"]:
                idade = f"**{idade} (novo)**"
            elif r.get("hospedagem_compartilhada"):
                idade = "subdomínio"
            md.append(f"| {i} | {r['titulo'].replace('|', '/')[:70]} | `{r['dominio']}` | {r['scans']} | {r['dias_com_scan']} | "
                      f"{idade} | {r['ultimo_scan']} | {r['plataforma'] or '—'} | {', '.join(r['nichos']) or '—'} | "
                      f"[buscar ads]({r['buscar_na_biblioteca']}) | [scan]({r['urlscan']}) |")
        md.append("")
    (pasta / "relatorio.md").write_text("\n".join(md), encoding="utf-8")


def main():
    configurar_saida()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--busca", action="append", choices=["rastreador", "checkout", "produto"],
                    help="quais buscas rodar (padrão: as três)")
    ap.add_argument("--dias", type=int, default=14, help="só scans dos últimos N dias (padrão 14)")
    ap.add_argument("--nicho", action="append", default=[], help="filtra por nicho de references/nichos.json")
    ap.add_argument("--palavra", action="append", default=[], help="exige a palavra no título da página")
    ap.add_argument("--consulta", help="consulta avançada do urlscan (substitui as buscas padrão)")
    ap.add_argument("--limite", type=int, default=300,
                    help="máximo de resultados por busca (padrão 300; sem chave o urlscan entrega até 100)")
    ap.add_argument("--pausa", type=float, default=2.5, help="segundos entre chamadas (padrão 2.5)")
    ap.add_argument("--rastreador", action="append", default=[], help="outro domínio de rastreador além da UTMify")
    ap.add_argument("--saida", help="pasta de saída (padrão garimpo/urlscan/<data>)")
    a = ap.parse_args()

    RASTREADORES.extend(x for x in a.rastreador if x not in RASTREADORES)
    nichos, sinais = carregar_nichos(), carregar_sinais()
    desconhecidos = [n for n in a.nicho if n not in nichos]
    if desconhecidos:
        ap.error(f"nicho desconhecido: {', '.join(desconhecidos)}. Use: {', '.join(nichos)}")
    palavras = [p.replace(" ", "?") for p in a.palavra]  # page.title não aceita espaço sem aspas
    consultas = ({"consulta": a.consulta} if a.consulta
                 else consultas_padrao(a.busca or ["rastreador", "checkout", "produto"], a.dias, palavras))

    cliente = Urlscan(a.pausa, os.environ.get("URLSCAN_API_KEY", ""))
    blocos, avisos, lidos = {}, [], 0
    for tipo, q in consultas.items():
        log(f"→ urlscan [{tipo}] {q[:110]}{'…' if len(q) > 110 else ''}")
        res, aviso = cliente.buscar(q, a.limite)
        lidos += len(res)
        log(f"   {len(res)} scans lidos")
        if aviso:
            avisos.append(f"[{tipo}] {aviso}")
            log("   ! " + aviso)
        blocos[tipo] = agrupar("produto" if tipo == "produto" else tipo, res, sinais, nichos, a.nicho)
        if aviso.startswith("LIMITE"):
            break

    nome = slug("-".join(a.nicho + a.palavra) or "geral", 30)
    pasta = Path(a.saida) if a.saida else PASTA_TRABALHO / "urlscan" / f"{datetime.now():%Y-%m-%d_%H%M}-{nome}"
    escrever(pasta, blocos, avisos, a)
    resumo = {"pasta": str(pasta), "scans_lidos": lidos, "chamadas_api": cliente.chamadas, "avisos": avisos,
              "por_busca": {t: len(v) for t, v in blocos.items()},
              "top": {t: [{k: r[k] for k in ("titulo", "dominio", "scans", "dias_com_scan", "idade_dominio_dias",
                                             "dominio_novo", "plataforma", "nichos", "url", "buscar_na_biblioteca")}
                          for r in v[:10]] for t, v in blocos.items()}}
    print(json.dumps(resumo, ensure_ascii=False, indent=1))
    if not lidos and not avisos:
        log("NENHUM_SCAN: aumente --dias, tire --palavra ou use outro nicho.")


if __name__ == "__main__":
    main()
