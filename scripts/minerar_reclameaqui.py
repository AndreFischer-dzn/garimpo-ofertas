#!/usr/bin/env python3
"""Garimpo pelo Reclame Aqui: produtos digitais com muitas reclamações recentes.

Lógica: produto que vende muito gera reclamação (reembolso, acesso, cobrança). Lemos as páginas
PÚBLICAS de reclamações das plataformas de infoproduto (Kiwify, Hotmart, Eduzz, Cakto...), tiramos
os nomes de produto citados nos títulos e trechos e contamos por produto e por nicho.

Só lê a primeira página de cada empresa (as mais recentes), com pausa longa entre elas. O Reclame Aqui
usa Cloudflare: se pedir verificação, o script PARA na hora (não insiste) e gera os links para você
abrir no navegador. Com --visivel o navegador aparece e você mesmo resolve a verificação.

Reclamação não é venda: é um indício de volume. Use para achar nomes e confirmar na Biblioteca.

Exemplos:
  python minerar_reclameaqui.py
  python minerar_reclameaqui.py --nicho culinaria --nicho artesanato
  python minerar_reclameaqui.py --empresa kiwify --empresa hotmart --visivel
  python minerar_reclameaqui.py --so-links --nicho educacao
"""
from __future__ import annotations

import argparse
import html
import json
import random
import re
import sys
import time
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from urllib.parse import quote

sys.path.insert(0, str(Path(__file__).resolve().parent))
from comum import (PASTA_TRABALHO, UA, carregar_nichos, configurar_saida, nichos_do_texto, salvar_json,  # noqa: E402
                   sem_acento, slug, url_busca)

RA = "https://www.reclameaqui.com.br"
EMPRESAS = ["kiwify", "hotmart", "eduzz", "cakto", "monetizze", "perfect-pay", "ticto", "braip", "greenn",
            "kirvano", "lastlink", "hubla"]
SINAIS_DESAFIO = ["um momento", "just a moment", "verificando", "checking your browser", "attention required",
                  "access denied", "acesso negado"]

# o que vem antes do nome do produto numa reclamação
GATILHO = (r"(?i:curso|cursos|ebook|e-book|livro|pack|kit|combo|m[eé]todo|mentoria|treinamento|forma[cç][aã]o|"
           r"programa|protocolo|desafio|planilha|guia|apostila|assinatura|plano|aplicativo|app|produto|"
           r"comunidade|clube|receitas?|moldes|mapas mentais|infoproduto|material)")
RE_GATILHO = re.compile(GATILHO + r"[ \t]+(?:(?i:chamado|intitulado|denominado|do|da|de|dos|das|o|a)\s+)?"
                        r"[\"'“”‘]?([A-ZÀ-Ý0-9][\wÀ-ÿ0-9+&.\-]*(?:[ \t]+(?:de|do|da|dos|das|e|com|para|em|by|\d+|"
                        r"[A-ZÀ-Ý0-9][\wÀ-ÿ0-9+&.\-]*)){0,6})", re.U)
RE_ASPAS = re.compile(r"[\"“”]([^\"“”]{4,60})[\"“”]")
# "(AI Makers Club)": nome entre parênteses com 2+ palavras começando em maiúscula
RE_PARENTESES = re.compile(r"\(((?:[A-ZÀ-Ý][\wÀ-ÿ&+.\-]*[ \t]+){1,5}[A-ZÀ-Ý][\wÀ-ÿ&+.\-]*)\)")
# palavras que encerram o nome (o resto já é a reclamação)
CORTE = re.compile(r"\s+(?:e\s+n[aã]o|n[aã]o|que|mas|pois|porque|por|pelo|pela|ap[oó]s|sem|no|na|nos|nas|"
                   r"comprei|paguei|recebi|j[aá]|at[eé]|desde|quando|e|[a-zà-ÿ]{3,}ei|ol[aá]|bom dia|boa tarde|boa noite|eu)\b.*$", re.I)
PARADAS = {"reembolso", "acesso", "cancelamento", "compra", "cobranca", "estorno", "pagamento", "suporte",
           "conta", "produto", "curso", "plataforma", "valor", "dinheiro", "cartao", "pix", "hotmart", "kiwify",
           "eduzz", "cakto", "monetizze", "ticto", "braip", "greenn", "kirvano", "lastlink", "hubla", "perfect pay"}

JS_RECLAMACOES = r"""() => {
  const out = [], vistos = new Set();
  for (const a of document.querySelectorAll('a[href]')) {
    const h = a.getAttribute('href') || '';
    if (!/^\/[^\/]+\/[^\/]+_[A-Za-z0-9_-]{6,}\/?$/.test(h) || vistos.has(h)) continue;
    const titulo = (a.innerText || '').trim();
    if (!titulo || /ler reclama/i.test(titulo)) continue;
    vistos.add(h);
    let c = a;
    for (let i = 0; i < 6 && c.parentElement; i++) { c = c.parentElement; if ((c.innerText || '').length > 160) break; }
    out.push({href: h, titulo, bloco: (c.innerText || '').slice(0, 600)});
  }
  return out;
}"""


def log(*a):
    print(*a, file=sys.stderr, flush=True)


def url_lista(empresa):
    return f"{RA}/empresa/{empresa}/lista-reclamacoes/"


def links_manuais(empresas, nichos_alvo, nichos):
    termos = [t for n in nichos_alvo for t in nichos.get(n, [])[:4]] or ["curso", "ebook", "pack", "receitas"]
    out = [{"empresa": e, "lista": url_lista(e)} for e in empresas]
    for t in termos[:12]:
        out.append({"termo": t,
                    "busca_reclame_aqui": f"{RA}/busca/?q={quote(t)}",
                    "google": "https://www.google.com/search?q=" + quote(f'site:reclameaqui.com.br "{t}" kiwify OR hotmart OR cakto OR eduzz')})
    return out


def quando(bloco):
    """'Há 56 min' / 'Há 2h' / 'Há 3 dias' / '14/12/2026' -> horas atrás (aprox.)."""
    b = sem_acento(bloco)
    m = re.search(r"ha (\d+)\s*(min|h|hora|horas|dia|dias|semana|semanas|mes|meses)\b", b)
    if m:
        n, u = int(m.group(1)), m.group(2)
        return n / 60 if u == "min" else n if u.startswith("h") else n * 24 if u.startswith("dia") \
            else n * 168 if u.startswith("semana") else n * 720
    m = re.search(r"\b(\d{4})-(\d{2})-(\d{2})\b", bloco)
    if m:
        try:
            d = datetime(int(m.group(1)), int(m.group(2)), int(m.group(3)))
            return max(0, (datetime.now() - d).total_seconds() / 3600)
        except ValueError:
            pass
    m = re.search(r"(\d{2})/(\d{2})/(\d{4})", bloco)
    if m:
        try:
            d = datetime(int(m.group(3)), int(m.group(2)), int(m.group(1)))
            return max(0, (datetime.now() - d).total_seconds() / 3600)
        except ValueError:
            return None
    return None


def nomes_de_produto(texto):
    achados = []
    texto = re.sub(r"\*+|(?:br/)+", " ", html.unescape(texto))
    linhas = [l.strip() for l in texto.splitlines() if l.strip()]
    for linha in linhas:
        achados += _nomes_na_linha(linha)
    return list(dict.fromkeys(achados))


def _nomes_na_linha(texto):
    achados = []
    for m in RE_GATILHO.finditer(texto):
        bruto = m.group(1)
        if m.end() >= len(texto) - 1 and len(texto) >= 100 and " " in bruto:
            bruto = bruto.rsplit(" ", 1)[0]  # o trecho da lista vem cortado: a última palavra pode estar pela metade
        nome = CORTE.sub("", bruto).strip(" .,:;-\"'“”")
        nome = re.sub(r"\s+(?:com|e|de|do|da|para|em)$", "", nome, flags=re.I)
        gatilho = texto[m.start():m.start(1)].split()
        if gatilho and gatilho[0][:1].isupper() and sem_acento(gatilho[0]) in GATILHOS_DO_NOME \
                and len(gatilho) == 1 and nome:
            nome = f"{gatilho[0]} {nome}"  # "Protocolo GG", "Método X": o gatilho faz parte do nome
        if 4 <= len(nome) <= 60 and sem_acento(nome) not in PARADAS and not nome.isdigit():
            achados.append(nome)
    for m in list(RE_ASPAS.finditer(texto)) + list(RE_PARENTESES.finditer(texto)):
        nome = m.group(1).strip()
        if sem_acento(nome) not in PARADAS:
            achados.append(nome)
    return list(dict.fromkeys(achados))


GATILHOS_DO_NOME = {"metodo", "protocolo", "desafio", "clube", "programa", "mentoria", "comunidade", "treinamento",
                    "formacao", "kit", "pack", "combo", "planilha", "guia"}
_VAZIAS = {"de", "do", "da", "dos", "das", "e", "com", "para", "em", "o", "a", "metodo", "curso", "pack", "kit",
           "ebook", "programa", "desafio", "guia", "plano", "app"}


def _sem_repetir(nomes):
    """Na mesma reclamação, 'Método Fábrica' e 'Fábrica de Páginas' são o mesmo produto: fica o mais longo."""
    mantidos = []
    for n in sorted(nomes, key=len, reverse=True):
        t = set(chave_produto(n).split()) - _VAZIAS
        if t and not any(t <= (set(chave_produto(m).split()) - _VAZIAS) or
                         len(t & (set(chave_produto(m).split()) - _VAZIAS)) >= max(1, len(t) - 1) for m in mantidos):
            mantidos.append(n)
    return mantidos


def chave_produto(nome):
    return re.sub(r"[^a-z0-9]+", " ", sem_acento(nome)).strip()


def _dicts(obj):
    pilha = [obj]
    while pilha:
        x = pilha.pop()
        if isinstance(x, dict):
            yield x
            pilha.extend(x.values())
        elif isinstance(x, list):
            pilha.extend(x)


def reclamacoes_do_json(respostas, empresa):
    """Reclamações completas a partir das respostas JSON que a página carrega."""
    itens, vistos = [], set()
    for resp in respostas:
        try:
            dados = resp.json()
        except Exception:  # noqa: BLE001
            continue
        for d in _dicts(dados):
            titulo = d.get("title")
            if not isinstance(titulo, str) or not ("description" in d or "status" in d):
                continue
            texto = re.sub(r"<[^>]+>", " ", str(d.get("description") or ""))
            texto = re.sub(r"[ \t]+", " ", texto).strip()[:1200]
            href = f"/{empresa}/{d['url']}/" if d.get("url") else ""
            chave = href or titulo
            if chave in vistos:
                continue
            vistos.add(chave)
            data = str(d.get("created") or d.get("creationDate") or "")[:10]
            itens.append({"href": href, "titulo": titulo.strip(), "bloco": f"{titulo}\n{texto}\n{data}", "fonte": "json"})
    return itens


class Navegador:
    def __init__(self, visivel):
        try:
            from playwright.sync_api import sync_playwright
        except ImportError:
            sys.exit("Playwright não instalado. Rode o setup da skill (scripts/setup.ps1 ou scripts/setup.sh).")
        self._pw = sync_playwright().start()
        self.browser = self._pw.chromium.launch(headless=not visivel)
        self.ctx = self.browser.new_context(locale="pt-BR", user_agent=UA, viewport={"width": 1366, "height": 900})
        self.visivel = visivel

    def fechar(self):
        try:
            self.browser.close()
        finally:
            self._pw.stop()

    def ler_empresa(self, empresa):
        """Devolve (reclamacoes, resumo_empresa, status) com status ok | bloqueado | nao_existe | erro."""
        page = self.ctx.new_page()
        respostas = []
        # o site carrega as reclamações em JSON,
        # que traz o texto inteiro; o DOM só mostra um trecho
        page.on("response", lambda resp: respostas.append(resp)
                if "reclameaqui" in resp.url and "json" in (resp.headers.get("content-type") or "") else None)
        try:
            r = page.goto(url_lista(empresa), wait_until="domcontentloaded", timeout=60000)
            espera = 45 if self.visivel else 12  # visível: dá tempo de você resolver a verificação
            for _ in range(espera // 2):
                page.wait_for_timeout(2000)
                if not any(s in sem_acento(page.title()) for s in SINAIS_DESAFIO):
                    break
            titulo = sem_acento(page.title())
            if any(s in titulo for s in SINAIS_DESAFIO):
                return [], {}, "bloqueado"
            if (r and r.status == 404) or "nao encontrad" in titulo:
                return [], {}, "nao_existe"
            for _ in range(3):
                page.mouse.wheel(0, 2500)
                page.wait_for_timeout(1200)
            itens = page.evaluate(JS_RECLAMACOES)
            do_json = reclamacoes_do_json(respostas, empresa)
            if do_json:
                vistos = {i["href"] for i in do_json}
                itens = do_json + [i for i in itens if i["href"] not in vistos]
            corpo = page.inner_text("body")
            resumo = {}
            m = re.search(r"Reclama[çc][õo]es recebidas\s*\|?\s*([\d.]+)", corpo.replace("\n", " | "))
            if m:
                resumo["reclamacoes_6_meses"] = int(m.group(1).replace(".", ""))
            m = re.search(r"Dados de (\d{2}/\d{2}/\d{4}) at[ée] (\d{2}/\d{2}/\d{4})", corpo)
            if m:
                resumo["periodo"] = f"{m.group(1)} a {m.group(2)}"
            prefixo = f"/{empresa}/"
            itens = [i for i in itens if i["href"].startswith(prefixo)] or itens
            return itens, resumo, "ok"
        except Exception as e:  # noqa: BLE001
            log(f"   ! erro: {e}")
            return [], {}, "erro"
        finally:
            page.close()


def analisar(reclamacoes, nichos, filtro_nichos):
    produtos = defaultdict(lambda: {"nome": "", "mencoes": 0, "empresas": set(), "nichos": set(), "horas": [],
                                    "exemplos": []})
    for rc in reclamacoes:
        texto = rc["titulo"] + "\n" + rc["bloco"]
        rc["nichos"] = nichos_do_texto(texto, nichos)
        rc["horas_atras"] = quando(rc["bloco"])
        rc["produtos"] = _sem_repetir(nomes_de_produto(texto))
        if filtro_nichos and not set(rc["nichos"]) & set(filtro_nichos):
            continue
        for nome in rc["produtos"]:
            p = produtos[chave_produto(nome)]
            if len(nome) > len(p["nome"]):
                p["nome"] = nome
            p["mencoes"] += 1
            p["empresas"].add(rc["empresa"])
            p["nichos"].update(rc["nichos"])
            if rc["horas_atras"] is not None:
                p["horas"].append(rc["horas_atras"])
            if len(p["exemplos"]) < 3:
                p["exemplos"].append({"titulo": rc["titulo"], "link": RA + rc["href"]})
    # une "Fábrica de Páginas" com "Método Fábrica de Páginas" (um nome contido no outro)
    chaves = sorted(produtos, key=len)
    for i, curta in enumerate(chaves):
        for longa in chaves[i + 1:]:
            if curta in produtos and longa in produtos and re.search(r"\b" + re.escape(curta) + r"\b", longa):
                a, b = produtos[curta], produtos.pop(longa)
                a["mencoes"] = max(a["mencoes"], b["mencoes"]) if a["exemplos"] == b["exemplos"] else a["mencoes"] + b["mencoes"]
                a["empresas"] |= b["empresas"]
                a["nichos"] |= b["nichos"]
                a["horas"] += b["horas"]
                a["exemplos"] = (a["exemplos"] + [x for x in b["exemplos"] if x not in a["exemplos"]])[:3]
    linhas = []
    for p in produtos.values():
        mais_recente = min(p["horas"]) if p["horas"] else None
        linhas.append({
            "produto": p["nome"],
            "mencoes": p["mencoes"],
            "plataformas": ", ".join(sorted(p["empresas"])),
            "nichos": sorted(p["nichos"]),
            "mais_recente": (f"há {int(mais_recente)}h" if mais_recente is not None and mais_recente < 48
                             else f"há {int(mais_recente // 24)} dias" if mais_recente is not None else "—"),
            "buscar_na_biblioteca": url_busca(p["nome"]),
            "exemplos": p["exemplos"],
        })
    linhas.sort(key=lambda x: (x["mencoes"], len(x["nichos"])), reverse=True)
    return linhas


def escrever(pasta, produtos, reclamacoes, empresas_info, bloqueado_em, links, args):
    salvar_json(pasta / "produtos.json", produtos)
    salvar_json(pasta / "reclamacoes.json", reclamacoes)
    salvar_json(pasta / "links-manuais.json", links)
    md = [f"# Garimpo Reclame Aqui — {datetime.now():%d/%m/%Y %H:%M}", "",
          f"Nichos: {', '.join(args.nicho) or 'todos'} · {len(reclamacoes)} reclamações recentes lidas", "",
          "> Muita reclamação = muita venda (indício, não prova). Confirme o produto na Biblioteca de Anúncios.", ""]
    if bloqueado_em:
        md += [f"> ⚠️ O Reclame Aqui pediu verificação em **{bloqueado_em}** e a coleta parou ali. "
               "Rode de novo com `--visivel` (você resolve a verificação) ou abra os links abaixo à mão.", ""]
    md += ["## Plataformas lidas", "", "| Plataforma | Status | Reclamações lidas | Reclamações em 6 meses (RA) |",
           "|---|---|---|---|"]
    for e, info in empresas_info.items():
        md.append(f"| [{e}]({url_lista(e)}) | {info['status']} | {info['lidas']} | {info.get('reclamacoes_6_meses', '—')} |")
    md += ["", "## Produtos citados", "", "| # | Produto | Menções | Plataforma | Nicho | Mais recente | Biblioteca |",
           "|---|---|---|---|---|---|---|"]
    for i, p in enumerate(produtos[:30], 1):
        md.append(f"| {i} | {p['produto'].replace('|', '/')} | **{p['mencoes']}** | {p['plataformas']} | "
                  f"{', '.join(p['nichos']) or '—'} | {p['mais_recente']} | [buscar ads]({p['buscar_na_biblioteca']}) |")
    md += ["", "## Reclamações recentes (amostra)", ""]
    for rc in reclamacoes[:40]:
        md.append(f"- [{rc['titulo']}]({RA + rc['href']}) · {rc['empresa']}"
                  + (f" · {', '.join(rc['nichos'])}" if rc.get("nichos") else ""))
    md += ["", "## Links para abrir à mão", ""]
    for l in links:
        if "lista" in l:
            md.append(f"- {l['empresa']}: {l['lista']}")
        else:
            md.append(f"- \"{l['termo']}\": [Reclame Aqui]({l['busca_reclame_aqui']}) · [Google]({l['google']})")
    (pasta / "relatorio.md").write_text("\n".join(md), encoding="utf-8")


def main():
    configurar_saida()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--empresa", action="append", default=[], help=f"slug no Reclame Aqui (padrão: {', '.join(EMPRESAS)})")
    ap.add_argument("--nicho", action="append", default=[], help="filtra por nicho de references/nichos.json")
    ap.add_argument("--pausa", type=float, default=8, help="segundos entre empresas (padrão 8 + sorteio)")
    ap.add_argument("--visivel", action="store_true", help="mostra o navegador (você resolve a verificação)")
    ap.add_argument("--so-links", action="store_true", help="não abre nada, só gera os links")
    ap.add_argument("--saida", help="pasta de saída (padrão garimpo/reclameaqui/<data>)")
    a = ap.parse_args()

    nichos = carregar_nichos()
    desconhecidos = [n for n in a.nicho if n not in nichos]
    if desconhecidos:
        ap.error(f"nicho desconhecido: {', '.join(desconhecidos)}. Use: {', '.join(nichos)}")
    empresas = a.empresa or EMPRESAS
    links = links_manuais(empresas, a.nicho, nichos)
    nome = slug("-".join(a.nicho) or "geral", 30)
    pasta = Path(a.saida) if a.saida else PASTA_TRABALHO / "reclameaqui" / f"{datetime.now():%Y-%m-%d_%H%M}-{nome}"

    if a.so_links:
        pasta.mkdir(parents=True, exist_ok=True)
        salvar_json(pasta / "links-manuais.json", links)
        print(json.dumps({"pasta": str(pasta), "links": links}, ensure_ascii=False, indent=1))
        return

    reclamacoes, info, bloqueado_em = [], {}, ""
    nav = Navegador(a.visivel)
    try:
        for i, emp in enumerate(empresas):
            if i:
                time.sleep(a.pausa + random.uniform(0, 4))
            log(f"→ Reclame Aqui: {emp}")
            itens, resumo, status = nav.ler_empresa(emp)
            info[emp] = {"status": status, "lidas": len(itens), **resumo}
            log(f"   {status} · {len(itens)} reclamações" +
                (f" · {resumo['reclamacoes_6_meses']} em 6 meses" if resumo.get("reclamacoes_6_meses") else ""))
            for it in itens:
                it["empresa"] = emp
            reclamacoes += itens
            if status == "bloqueado":
                bloqueado_em = emp
                log("   ! verificação da Cloudflare: parando aqui (não insisto). Use --visivel ou os links.")
                for resto in empresas[i + 1:]:
                    info[resto] = {"status": "não lida (parou no bloqueio)", "lidas": 0}
                break
    finally:
        nav.fechar()

    produtos = analisar(reclamacoes, nichos, a.nicho)
    escrever(pasta, produtos, reclamacoes, info, bloqueado_em, links, a)
    print(json.dumps({
        "pasta": str(pasta), "reclamacoes_lidas": len(reclamacoes), "produtos": len(produtos),
        "bloqueado_em": bloqueado_em, "plataformas": info,
        "top": [{k: p[k] for k in ("produto", "mencoes", "plataformas", "nichos", "mais_recente", "buscar_na_biblioteca")}
                for p in produtos[:15]],
        "links_manuais": links if (bloqueado_em or not reclamacoes) else "ver links-manuais.json",
    }, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
