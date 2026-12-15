#!/usr/bin/env python3
"""Garimpo de Ofertas: minera ofertas de infoproduto escaladas na Biblioteca de Anúncios da Meta.

Abre a Biblioteca num navegador próprio e invisível (Playwright), lê os anúncios ativos de
cada busca, descarta o que não parece infoproduto, agrupa por oferta (domínio da página de
destino) e ranqueia por sinais de escala: nº de anúncios, dias no ar, criativos novos,
variações e contas diferentes rodando a mesma oferta.

Exemplos:
  python minerar.py --termo '"acesso imediato" receitas' --termo "receitas fit pdf"
  python minerar.py --termos-arquivo garimpo/termos.txt --pais BR,PT --aprofundar 5
  python minerar.py --pagina-id 123456789012345          # todos os anúncios de um anunciante
  python minerar.py --termo "crochê" --so-links          # só gera os links para abrir à mão
  python minerar.py --login                             # entra no Facebook uma vez (se pedir login)
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import os
import random
import statistics
import sys
import time
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from comum import (PASTA_TRABALHO, UA, agora_ts, carregar_config, carregar_sinais, chave_oferta, classificar,  # noqa: E402
                   configurar_saida, dominio, impressao_copy, limpar_link, salvar_json, tipo_landing, extrair_anuncios, extrair_total, fmt_preco, ler_html, ler_resposta, precos, slug,
                   total_do_texto, url_anuncio, url_busca, url_pagina)

SINAIS_RATE_LIMIT = ["Rate limit exceeded", "\"code\":1675004", "\"code\": 1675004"]
SINAIS_BLOQUEIO = ["tente novamente mais tarde", "try again later", "temporariamente bloqueado",
                   "temporarily blocked", "rate limit", "faça login para continuar", "log in to continue",
                   "entre no facebook", "log into facebook"]


def log(*a):
    print(*a, file=sys.stderr, flush=True)


# ---------------------------------------------------------------- navegador

class Biblioteca:
    def __init__(self, visivel=False, sessao=None, pausa=2.5):
        try:
            from playwright.sync_api import sync_playwright
        except ImportError:
            sys.exit("Playwright não instalado. Rode o setup da skill: "
                     "bash scripts/setup.sh  (Windows: powershell -File scripts/setup.ps1)")
        self._pw = sync_playwright().start()
        self.browser = self._pw.chromium.launch(headless=not visivel)
        opts = dict(locale="pt-BR", user_agent=UA, viewport={"width": 1366, "height": 900})
        if sessao and Path(sessao).exists():
            opts["storage_state"] = str(sessao)
        self.ctx = self.browser.new_context(**opts)
        self.pausa = pausa

    def fechar(self):
        try:
            self.browser.close()
        finally:
            self._pw.stop()

    @staticmethod
    def _cookies(page):
        for nome in ["Recusar cookies opcionais", "Permitir apenas cookies essenciais",
                     "Decline optional cookies", "Only allow essential cookies", "Rechazar cookies opcionales"]:
            try:
                b = page.get_by_role("button", name=nome)
                if b.count():
                    b.first.click(timeout=2000)
                    page.wait_for_timeout(700)
                    return
            except Exception:
                pass

    def abrir(self, url, rolagens=0):
        """Devolve (anuncios, total_informado, bloqueado)."""
        page = self.ctx.new_page()
        fila = []
        page.on("response", lambda r: fila.append(r) if "/api/graphql" in r.url else None)
        anuncios, total = {}, None

        def absorver(objs):
            nonlocal total
            for ad in extrair_anuncios(objs):
                anuncios.setdefault(ad["ad_id"], ad)
            t = extrair_total(objs)
            if t is not None:
                total = t

        limitado = False

        def esvaziar_fila():
            nonlocal limitado
            while fila:
                r = fila.pop(0)
                try:
                    txt = r.text()
                except Exception:
                    continue
                if any(x in txt for x in SINAIS_RATE_LIMIT):
                    limitado = True
                try:
                    absorver(ler_resposta(txt))
                except Exception:
                    pass

        texto = ""
        try:
            page.goto(url, wait_until="domcontentloaded", timeout=60000)
            page.wait_for_timeout(3500)
            self._cookies(page)
            absorver(ler_html(page.content()))
            esvaziar_fila()
            parado = 0
            for _ in range(rolagens):
                if total and len(anuncios) >= total:
                    break
                antes = len(anuncios)
                page.mouse.move(683, 450)
                page.mouse.wheel(0, 6000)
                page.wait_for_timeout(int((self.pausa + random.uniform(0, 1.2)) * 1000))
                for _ in range(8):  # a Meta às vezes demora: espera a resposta chegar (até +4 s)
                    if fila:
                        page.wait_for_timeout(600)
                        break
                    page.wait_for_timeout(500)
                esvaziar_fila()
                if len(anuncios) == antes:
                    # travou: rola até o fim pela página e espera mais um pouco antes de desistir
                    page.keyboard.press("Escape")
                    page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
                    page.wait_for_timeout(3000)
                    esvaziar_fila()
                parado = parado + 1 if len(anuncios) == antes else 0
                if parado >= 3:
                    break
            texto = page.inner_text("body")[:30000]
        except Exception as e:
            log(f"   ! erro ao abrir: {e}")
        finally:
            page.close()
        baixo = texto.lower()
        bloqueado = (not anuncios and any(s in baixo for s in SINAIS_BLOQUEIO)) or (limitado and len(anuncios) < 10)
        if limitado:
            log("   ! a Meta respondeu 'Rate limit exceeded': espere alguns minutos ou use --fonte api")
        if total is None:
            total = total_do_texto(texto)
        return list(anuncios.values()), total, bloqueado


    # mesma interface da FonteAPI
    def buscar(self, termo, pais, midia, rolagens):
        return self.abrir(url_busca(termo, pais, midia), rolagens)

    def pagina(self, page_id, pais, rolagens):
        return self.abrir(url_pagina(page_id, pais), rolagens)


class FonteAPI:
    """Biblioteca de Anúncios pela API da ScrapeCreators (https://docs.scrapecreators.com).
    Útil quando a Meta bloqueia o navegador. GASTA CRÉDITOS: 1 crédito por página de resultado."""
    BASE = "https://api.scrapecreators.com/v1/facebook/adLibrary"
    MIDIA = {"all": "ALL", "video": "VIDEO", "image": "IMAGE", "meme": "MEME", "none": "NONE"}

    def __init__(self, chave, paginas=2, pausa=1.0):
        self.chave, self.paginas, self.pausa = chave, max(1, paginas), pausa
        self.creditos_gastos = 0
        self.creditos_restantes = None
        self.erro_fatal = ""

    def fechar(self):
        pass

    def _get(self, caminho, params):
        import urllib.error
        import urllib.request
        from urllib.parse import urlencode
        req = urllib.request.Request(f"{self.BASE}/{caminho}?{urlencode(params)}",
                                     headers={"x-api-key": self.chave, "Accept": "application/json",
                                              "User-Agent": "garimpo-ofertas/1.1"})
        try:
            with urllib.request.urlopen(req, timeout=90) as r:
                return json.loads(r.read().decode("utf-8")), ""
        except urllib.error.HTTPError as e:
            corpo = e.read().decode("utf-8", "replace")[:200]
            if e.code == 401:
                self.erro_fatal = "a API recusou a chave (HTTP 401): confira SCRAPECREATORS_API_KEY"
            elif e.code == 402:
                self.erro_fatal = "créditos da ScrapeCreators acabaram (HTTP 402)"
            return None, f"HTTP {e.code}: {corpo}"
        except Exception as e:  # noqa: BLE001
            return None, f"falha de conexão: {e}"

    def _coletar(self, caminho, params, chave_lista):
        brutos, total, cursor = [], None, None
        for i in range(self.paginas):
            if self.erro_fatal:
                break
            if cursor:
                params["cursor"] = cursor
            dados, erro = self._get(caminho, dict(params))
            if dados is None:
                log(f"   ! API: {erro}")
                break
            self.creditos_gastos += int(dados.get("credits_charged") or 1)
            if dados.get("credits_remaining") is not None:
                self.creditos_restantes = dados["credits_remaining"]
            lote = dados.get(chave_lista) or dados.get("searchResults") or dados.get("results") or []
            brutos.append({"lote": lote})
            if isinstance(dados.get("searchResultsCount"), int):
                total = dados["searchResultsCount"]
            cursor = dados.get("cursor")
            log(f"   API página {i + 1}: {len(lote)} anúncios (créditos restantes: {self.creditos_restantes})")
            if not cursor or not lote:
                break
            time.sleep(self.pausa)
        return extrair_anuncios(brutos), total, bool(self.erro_fatal)

    def buscar(self, termo, pais, midia, rolagens=None):
        params = {"query": termo, "country": pais, "status": "ACTIVE", "media_type": self.MIDIA.get(midia, "ALL"),
                  "search_type": "keyword_unordered", "ad_type": "all"}
        return self._coletar("search/ads", params, "searchResults")

    def pagina(self, page_id, pais, rolagens=None):
        params = {"pageId": page_id, "country": pais, "status": "ACTIVE", "media_type": "ALL"}
        return self._coletar("company/ads", params, "results")


def fazer_login(sessao: Path):
    from playwright.sync_api import sync_playwright
    sessao.parent.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as pw:
        b = pw.chromium.launch(headless=False)
        ctx = b.new_context(locale="pt-BR", user_agent=UA)
        page = ctx.new_page()
        page.goto("https://www.facebook.com/login")
        log("Entre na sua conta na janela que abriu. Aguardo até 5 minutos...")
        for _ in range(150):
            if any(c["name"] == "c_user" for c in ctx.cookies()):
                break
            page.wait_for_timeout(2000)
        else:
            b.close()
            sys.exit("Login não detectado. Rode de novo quando quiser.")
        ctx.storage_state(path=str(sessao))
        b.close()
    log(f"Sessão salva em {sessao}. As próximas minerações usam ela automaticamente.")


# ---------------------------------------------------------------- análise

def dias(ts, agora):
    return int((agora - ts) / 86400) if ts else 0


def _agrupar_sem_dominio(ads):
    """Anúncios sem domínio próprio (X1, Messenger, formulário) não têm como ser agrupados pelo
    link. Une por página E pela impressão da copy: a mesma copy em páginas diferentes = mesma
    oferta rodando em rede de páginas."""
    pai = {}

    def achar(x):
        while pai.setdefault(x, x) != x:
            pai[x] = pai[pai[x]]
            x = pai[x]
        return x

    for a in ads:
        p = "p:" + (a["page_id"] or a["pagina"])
        achar(p)
        imp = impressao_copy(a["texto"])
        if imp:
            pai[achar("c:" + imp)] = achar(p)
    grupos = {}
    for a in ads:
        raiz = achar("p:" + (a["page_id"] or a["pagina"]))
        grupos.setdefault(raiz, []).append(a)
    return grupos


def analisar(anuncios, cfg, sinais, ativos_por_pagina, incluir_tudo=False, sem_x1=False, por_dominio=None):
    por_dominio = por_dominio or {}
    agora = agora_ts()
    descartadas = {}
    por_oferta = defaultdict(list)
    sem_dominio = []
    for ad in anuncios:
        c = classificar(ad, sinais)
        ad.update({"info_pontos": c["pontos"], "info_sinais": c["sinais"], "checkout": c["checkout"],
                   "dias": dias(ad["inicio_ts"], agora), "x1": c["motivo"] == "x1"})
        if not incluir_tudo and c["motivo"]:
            if c["motivo"] != "x1":
                descartadas[ad["pagina"] or ad["page_id"]] = c["motivo"]
                continue
            if sem_x1:
                descartadas[ad["pagina"] or ad["page_id"]] = "vende pelo WhatsApp/Direct (X1)"
                continue
        chave = chave_oferta(ad["link"], sinais)
        if chave:
            ad["oferta"] = chave
            por_oferta[chave].append(ad)
        else:
            sem_dominio.append(ad)
    for ads in _agrupar_sem_dominio(sem_dominio).values():
        pagina_top = Counter(a["page_id"] or a["pagina"] for a in ads).most_common(1)[0][0]
        prefixo = "x1" if any(a["x1"] for a in ads) else "pagina"
        chave = f"{prefixo}:{pagina_top}"
        for a in ads:
            a["oferta"] = chave
        por_oferta[chave].extend(ads)

    t = cfg["temperatura"]
    linhas = []
    for chave, ads in por_oferta.items():
        melhor_info = max(a["info_pontos"] for a in ads)
        if not incluir_tudo and melhor_info < cfg["min_pontos_infoproduto"]:
            descartadas[ads[0]["pagina"] or chave] = f"não parece infoproduto (pontos {melhor_info})"
            continue
        grupos = {}
        for a in ads:
            g = a["grupo_criativo"] or a["ad_id"]
            grupos[g] = max(grupos.get(g, 1), a["variacoes"])
        estimados = sum(grupos.values())
        if estimados < cfg["min_anuncios_para_listar"] and not incluir_tudo:
            continue
        paginas = {}
        for a in ads:
            paginas[a["page_id"] or a["pagina"]] = a["pagina"]
        ativos_pag = [ativos_por_pagina[p] for p in paginas if ativos_por_pagina.get(p) is not None]
        lista_dias = [a["dias"] for a in ads if a["inicio_ts"]] or [0]
        dias_max = max(lista_dias)
        novos_7d = sum(1 for a in ads if a["inicio_ts"] and a["dias"] <= 7)
        videos = sum(1 for a in ads if a["tem_video"])
        formatos = Counter(a["formato"] for a in ads if a["formato"])
        plataformas = sorted({p for a in ads for p in a["plataformas"]})
        todos_precos = sorted({p for a in ads for p in precos(a["texto"])})
        low = [p for p in todos_precos if cfg["preco_low_min"] <= p <= cfg["preco_low_max"]]
        checkouts = sorted({a["checkout"] for a in ads if a["checkout"]})
        top = max(ads, key=lambda a: (a["variacoes"], a["dias"]))
        alerta = next((a.get("alerta") for a in ads if a.get("alerta")), "")

        dom_info = por_dominio.get(chave) or {}
        base = max(estimados, 0.5 * max(ativos_pag or [0]), 0.8 * (dom_info.get("anuncios") or 0))
        escala = min(1.0, math.log1p(base) / math.log1p(150)) * 40
        longevidade = min(dias_max, 60) / 60 * 25
        momento = min(novos_7d, 10) / 10 * 20
        diversidade = (5 if len(paginas) > 1 or (dom_info.get("anunciantes") or 0) > 1 else 0) + (5 if videos >= 2 else 0) + \
                      (5 if len(formatos) >= 2 or len(plataformas) >= 3 else 0)
        score = round(escala + longevidade + momento + diversidade, 1)

        if estimados >= t["quente_min_anuncios"] and novos_7d >= t["quente_min_novos_7d"]:
            temp, motivo = "QUENTE", f"{estimados} anúncios e {novos_7d} novos nos últimos 7 dias: está colocando verba"
        elif estimados >= t["morna_min_anuncios"] or (novos_7d >= t["quente_min_novos_7d"] and estimados >= 5):
            temp = "MORNA"
            motivo = (f"{estimados} anúncios, mas só {novos_7d} novos em 7 dias: validada, ritmo estável"
                      if novos_7d < t["quente_min_novos_7d"] else
                      f"oferta nova ganhando tração ({novos_7d} criativos novos em 7 dias)")
        else:
            temp, motivo = "FRIA", f"poucos anúncios ({estimados}); serve como referência de ângulo"

        linhas.append({
            "oferta": chave,
            "paginas": " · ".join((n or p).replace("|", "/") for p, n in paginas.items()),
            "page_ids": ",".join(p for p in paginas if str(p).isdigit()),
            "n_paginas": len(paginas),
            "anuncios_vistos": len(ads),
            "anuncios_estimados": estimados,
            "ativos_no_anunciante": max(ativos_pag) if ativos_pag else "",
            "dias_max": dias_max,
            "dias_mediana": int(statistics.median(lista_dias)),
            "novos_7d": novos_7d,
            "criativos_video": videos,
            "formatos": ", ".join(f"{k.lower()} {v}" for k, v in formatos.most_common()),
            "plataformas": ", ".join(plataformas),
            "precos": " / ".join(fmt_preco(p, cfg["moeda"]) for p in (low or todos_precos[:4])),
            "low_ticket": bool(low),
            "checkout": ", ".join(checkouts),
            "x1": any(a["x1"] for a in ads),
            "temperatura": temp,
            "motivo_temperatura": motivo,
            "score": score,
            "alerta": alerta,
            "por_que_infoproduto": "; ".join(top["info_sinais"] or max(ads, key=lambda a: a["info_pontos"])["info_sinais"]),
            "termos": ", ".join(sorted({a["_termo"] for a in ads})),
            "paises": ", ".join(sorted({a["_pais"] for a in ads})),
            "landing": limpar_link(top["link"]),
            "tipo_landing": tipo_landing(top["link"], sinais) or ("conversa no WhatsApp" if top.get("x1") else ""),
            "anuncios_no_dominio": dom_info.get("anuncios", ""),
            "anunciantes_no_dominio": dom_info.get("anunciantes", ""),
            "dominio": "WhatsApp (X1)" if top.get("x1") and not chave_oferta(top["link"], sinais) else dominio(top["link"]),
            "anuncio_top": url_anuncio(top["ad_id"]),
            "biblioteca_anunciante": url_pagina(top["page_id"], top["_pais"]) if top["page_id"].isdigit() else "",
            "copy_top": top["texto"][:220].replace("\n", " "),
            "thumb": top["thumb"],
        })
    linhas.sort(key=lambda r: r["score"], reverse=True)
    for i, r in enumerate(linhas, 1):
        r["rank"] = i
    return linhas, descartadas


def aplicar_historico(linhas, arquivo: Path):
    hist = {}
    if arquivo.exists():
        try:
            hist = json.loads(arquivo.read_text(encoding="utf-8"))
        except ValueError:
            hist = {}
    hoje = datetime.now().strftime("%Y-%m-%d")
    for r in linhas:
        registros = hist.get(r["oferta"], [])
        anterior = next((x for x in reversed(registros) if x["data"] != hoje), None)
        if anterior:
            delta = r["anuncios_estimados"] - anterior["anuncios"]
            r["variacao_desde_ultima"] = f"{delta:+d} desde {anterior['data']}"
            if delta >= max(5, 0.3 * anterior["anuncios"]):
                r["motivo_temperatura"] += f" | ESCALANDO AGORA ({delta:+d} anúncios desde {anterior['data']})"
        else:
            r["variacao_desde_ultima"] = "primeira vez vista"
        registros = [x for x in registros if x["data"] != hoje]
        registros.append({"data": hoje, "anuncios": r["anuncios_estimados"], "score": r["score"]})
        hist[r["oferta"]] = registros[-30:]
    arquivo.parent.mkdir(parents=True, exist_ok=True)
    arquivo.write_text(json.dumps(hist, ensure_ascii=False, indent=1), encoding="utf-8")


# ---------------------------------------------------------------- saída

ICONE = {"QUENTE": "🔥", "MORNA": "🌤️", "FRIA": "❄️"}


def escrever(pasta: Path, linhas, descartadas, anuncios, termos, paises, bloqueios, ativos_por_pagina=None,
             por_dominio=None, fonte="navegador"):
    pasta.mkdir(parents=True, exist_ok=True)
    (pasta / "meta.json").write_text(json.dumps({
        "data": datetime.now().isoformat(timespec="minutes"), "termos": termos, "paises": paises,
        "bloqueios": bloqueios, "ativos_por_pagina": ativos_por_pagina or {},
        "por_dominio": por_dominio or {}, "fonte": fonte}, ensure_ascii=False, indent=1),
        encoding="utf-8")
    (pasta / "ofertas.json").write_text(json.dumps(linhas, ensure_ascii=False, indent=1), encoding="utf-8")
    (pasta / "anuncios.json").write_text(json.dumps(anuncios, ensure_ascii=False, indent=1), encoding="utf-8")
    (pasta / "descartadas.json").write_text(json.dumps(descartadas, ensure_ascii=False, indent=1), encoding="utf-8")
    if linhas:
        with open(pasta / "ofertas.csv", "w", newline="", encoding="utf-8-sig") as f:
            w = csv.DictWriter(f, fieldnames=list(linhas[0].keys()), delimiter=";")
            w.writeheader()
            w.writerows(linhas)

    cont = Counter(r["temperatura"] for r in linhas)
    md = [f"# Garimpo de ofertas — {datetime.now():%d/%m/%Y %H:%M}", "",
          f"Termos: {', '.join(termos)}  ·  Países: {', '.join(paises)}", "",
          f"🔥 {cont['QUENTE']} quentes · 🌤️ {cont['MORNA']} mornas · ❄️ {cont['FRIA']} frias · "
          f"{len(anuncios)} anúncios lidos · {len(descartadas)} anunciantes descartados", ""]
    if bloqueios:
        md += ["> ⚠️ A Biblioteca bloqueou ou pediu login em: " + ", ".join(bloqueios) +
               ". Rode `minerar.py --login` uma vez e tente de novo.", ""]
    md += ["| # | Oferta | Anúncios | Temp. | Score | Dias no ar | Novos 7d | Preço | Checkout | Variação |",
           "|---|---|---|---|---|---|---|---|---|---|"]
    for r in linhas[:40]:
        anuncios_txt = f"**{r['anuncios_estimados']}**"
        if r["ativos_no_anunciante"]:
            anuncios_txt += f" ({r['ativos_no_anunciante']} na conta)"
        if r.get("anuncios_no_dominio"):
            anuncios_txt += f" (~{r['anuncios_no_dominio']} no domínio, {r['anunciantes_no_dominio']} contas)"
        aviso = " ⚠️" if r["alerta"] else ""
        md.append(f"| {r['rank']} | [{r['paginas'][:40]}{aviso}]({r['biblioteca_anunciante'] or r['anuncio_top']}) "
                  f"<br>`{r['dominio'] or r['oferta']}` | {anuncios_txt} | {ICONE[r['temperatura']]} {r['temperatura']} | "
                  f"{r['score']} | {r['dias_max']} | {r['novos_7d']} | {r['precos'] or '—'} | {r['checkout'] or '—'} | "
                  f"{r['variacao_desde_ultima']} |")
    md += ["", "## Detalhe do top 10", ""]
    for r in linhas[:10]:
        md += [f"### {r['rank']}. {r['paginas'][:60]} — {ICONE[r['temperatura']]} {r['temperatura']} (score {r['score']})",
               f"- Por quê: {r['motivo_temperatura']}",
               f"- Página de destino: {r['landing'] or '—'}",
               f"- Anúncio mais forte: {r['anuncio_top']}",
               f"- Formatos: {r['formatos'] or '—'} · Plataformas: {r['plataformas'] or '—'}"
               + (f" · Landing: {r['tipo_landing']}" if r.get("tipo_landing") else ""),
               f"- Sinais de infoproduto: {r['por_que_infoproduto'] or '—'}",
               f"- Trecho da copy: _{r['copy_top']}_"]
        if r["alerta"]:
            md.append(f"- ⚠️ {r['alerta']}: cuidado ao modelar (políticas da Meta / CDC)")
        md.append("")
    if descartadas:
        md += ["## Descartados", ""] + [f"- {k}: {v}" for k, v in list(descartadas.items())[:60]]
    (pasta / "relatorio.md").write_text("\n".join(md), encoding="utf-8")


# ---------------------------------------------------------------- extras

def baixar_thumbs(linhas, pasta: Path):
    """Miniaturas do anúncio mais forte de cada oferta, só para estudo do padrão visual."""
    import urllib.request
    pasta.mkdir(parents=True, exist_ok=True)
    (pasta / "LEIA.txt").write_text(
        "Miniaturas de anúncios de TERCEIROS, salvas só para estudar o padrão visual (enquadramento, texto na tela,\n"
        "tipo de criativo). Não reutilize, não edite por cima e não suba como seu criativo: direito autoral e\n"
        "conta de anúncios derrubada. Apague quando terminar o estudo.\n", encoding="utf-8")
    salvos = []
    for r in linhas:
        if not r.get("thumb"):
            continue
        nome = f"{r['rank']:02d}-{slug(r['paginas'], 30)}.jpg"
        try:
            req = urllib.request.Request(r["thumb"], headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=30) as resp:
                dados = resp.read(5_000_000)
            (pasta / nome).write_bytes(dados)
            r["thumb_local"] = str(pasta / nome)
            salvos.append(nome)
        except Exception as e:  # noqa: BLE001  (link da Meta expira em poucas horas)
            log(f"   ! miniatura {nome}: {e}")
        time.sleep(0.5)
    return salvos


def registrar_termos(termos, paises, anuncios, linhas, totais, arquivo: Path):
    """Memória de quais buscas rendem: anúncios, ofertas e quentes por termo e país."""
    try:
        mem = json.loads(arquivo.read_text(encoding="utf-8")) if arquivo.exists() else {}
    except ValueError:
        mem = {}
    hoje = datetime.now().strftime("%Y-%m-%d")
    for p in paises:
        for t in termos:
            rel = [r for r in linhas if t in r["termos"].split(", ") and p in r["paises"].split(", ")]
            reg = {"data": hoje, "anuncios": sum(1 for x in anuncios if x.get("_termo") == t and x.get("_pais") == p),
                   "total_meta": totais.get(f"[{p}] {t}"), "ofertas": len(rel),
                   "quentes": sum(1 for r in rel if r["temperatura"] == "QUENTE"),
                   "mornas": sum(1 for r in rel if r["temperatura"] == "MORNA")}
            k = f"{p}|{t}"
            mem[k] = ([x for x in mem.get(k, []) if x["data"] != hoje] + [reg])[-20:]
    salvar_json(arquivo, mem)


def radar(pasta_trabalho: Path, top=15):
    """Quem mais cresceu entre as duas últimas medições e quais termos mais renderam."""
    saida = {"subindo": [], "caindo": [], "termos_que_mais_rendem": []}
    hist_arq = pasta_trabalho / "historico.json"
    if hist_arq.exists():
        hist = json.loads(hist_arq.read_text(encoding="utf-8"))
        movs = []
        for oferta, regs in hist.items():
            if len(regs) >= 2:
                a, b = regs[-2], regs[-1]
                movs.append({"oferta": oferta, "de": a["anuncios"], "para": b["anuncios"],
                             "variacao": b["anuncios"] - a["anuncios"], "periodo": f"{a['data']} → {b['data']}",
                             "medicoes": len(regs)})
        movs.sort(key=lambda m: m["variacao"], reverse=True)
        saida["subindo"] = [m for m in movs if m["variacao"] > 0][:top]
        saida["caindo"] = [m for m in reversed(movs) if m["variacao"] < 0][:5]
        saida["ofertas_no_historico"] = len(hist)
    mem_arq = pasta_trabalho / "termos-rendimento.json"
    if mem_arq.exists():
        mem = json.loads(mem_arq.read_text(encoding="utf-8"))
        ranking = []
        for k, regs in mem.items():
            pais, termo = k.split("|", 1)
            ult = regs[-1]
            ranking.append({"termo": termo, "pais": pais, "quentes": ult["quentes"], "mornas": ult["mornas"],
                            "ofertas": ult["ofertas"], "anuncios": ult["anuncios"], "data": ult["data"],
                            "vezes_rodado": len(regs)})
        ranking.sort(key=lambda r: (r["quentes"] * 3 + r["mornas"], r["ofertas"]), reverse=True)
        saida["termos_que_mais_rendem"] = ranking[:top]
    if not saida["subindo"] and not saida["termos_que_mais_rendem"]:
        saida["aviso"] = "Sem histórico suficiente: rode a mesma mineração de novo daqui a alguns dias."
    return saida


# ---------------------------------------------------------------- principal

def main():
    configurar_saida()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--termo", action="append", default=[], help="busca (pode repetir). Aspas = frase exata")
    ap.add_argument("--termos-arquivo", help="arquivo com um termo por linha")
    ap.add_argument("--pagina-id", action="append", default=[], help="lê todos os anúncios de um anunciante")
    ap.add_argument("--pais", help="BR, PT, US, ES, MX... (vários separados por vírgula)")
    ap.add_argument("--midia", default="all", choices=["all", "video", "image", "meme", "none"])
    ap.add_argument("--rolagens", type=int, help="quantas vezes rolar cada busca (mais = mais anúncios)")
    ap.add_argument("--aprofundar", type=int, default=3,
                    help="abre a conta dos N melhores anunciantes para contar todos os anúncios ativos")
    ap.add_argument("--aprofundar-dominio", type=int, default=0,
                    help="busca o domínio das N melhores ofertas na Biblioteca para contar todos os anúncios "
                         "(inclui afiliados e outras contas)")
    ap.add_argument("--fonte", default="navegador", choices=["navegador", "api"],
                    help="api = ScrapeCreators (chave em SCRAPECREATORS_API_KEY; GASTA CRÉDITOS)")
    ap.add_argument("--paginas-api", type=int, default=2, help="páginas por busca na API (1 crédito cada; padrão 2)")
    ap.add_argument("--baixar-thumbs", action="store_true",
                    help="salva as miniaturas do top 10 em <pasta>/thumbs, SÓ PARA ESTUDO (nunca reutilize)")
    ap.add_argument("--radar", action="store_true",
                    help="não minera: mostra quem mais cresceu no histórico e os termos que mais renderam")
    ap.add_argument("--incluir-tudo", action="store_true", help="não descarta o que não parece infoproduto")
    ap.add_argument("--sem-x1", action="store_true", help="descarta quem vende pelo WhatsApp/Direct (X1)")
    ap.add_argument("--visivel", action="store_true", help="mostra o navegador (útil se pedir verificação)")
    ap.add_argument("--sessao", default=str(PASTA_TRABALHO / "sessao.json"))
    ap.add_argument("--login", action="store_true", help="abre o Facebook para você entrar uma vez")
    ap.add_argument("--so-links", action="store_true", help="só imprime os links das buscas, sem abrir nada")
    ap.add_argument("--de-arquivo", action="append", default=[],
                    help="lê respostas/HTML salvos em vez de abrir o navegador (testes)")
    ap.add_argument("--saida", help="pasta de saída (padrão: garimpo/mineracoes/<data>-<termo>)")
    ap.add_argument("--reanalisar", metavar="PASTA",
                    help="refaz o ranking de uma mineração salva (sem abrir a Meta de novo)")
    a = ap.parse_args()

    cfg = carregar_config()
    sinais = carregar_sinais()
    sessao = Path(a.sessao)
    if a.login:
        fazer_login(sessao)
        return
    if a.radar:
        print(json.dumps(radar(PASTA_TRABALHO), ensure_ascii=False, indent=1))
        return

    termos = list(a.termo)
    if a.termos_arquivo:
        termos += [t.strip() for t in Path(a.termos_arquivo).read_text(encoding="utf-8").splitlines()
                   if t.strip() and not t.startswith("#")]
    termos += cfg.get("termos_extras") or []
    termos = list(dict.fromkeys(termos))
    paises = [p.strip().upper() for p in (a.pais or cfg["pais"]).split(",") if p.strip()]
    rolagens = a.rolagens if a.rolagens is not None else cfg["rolagens"]

    if a.reanalisar:
        pasta_r = Path(a.reanalisar)
        meta = json.loads((pasta_r / "meta.json").read_text(encoding="utf-8")) if (pasta_r / "meta.json").exists() else {}
        termos = termos or meta.get("termos") or [pasta_r.name]
        paises = meta.get("paises") or paises
        lista_r = json.loads((pasta_r / "anuncios.json").read_text(encoding="utf-8"))
        a.de_arquivo = ["(reanálise)"]  # só para pular o navegador
        a.saida = a.saida or str(pasta_r)

    if not termos and not a.pagina_id and not a.de_arquivo:
        ap.error("informe --termo, --termos-arquivo ou --pagina-id")

    if a.so_links:
        for p in paises:
            for t in termos:
                print(f"[{p}] {t}\n  {url_busca(t, p, a.midia)}")
            for pid in a.pagina_id:
                print(f"[{p}] anunciante {pid}\n  {url_pagina(pid, p)}")
        return

    anuncios, bloqueios, ativos_por_pagina = {}, [], {}
    totais_busca, por_dominio = {}, {}

    def guardar(lista, termo, pais):
        for ad in lista:
            ad.setdefault("_termo", termo)
            ad.setdefault("_pais", pais)
            anuncios.setdefault(ad["ad_id"], ad)

    if a.reanalisar:
        for ad in lista_r:
            anuncios.setdefault(ad["ad_id"], ad)
        ativos_por_pagina.update(meta.get("ativos_por_pagina") or {})
        por_dominio.update(meta.get("por_dominio") or {})
        bloqueios = meta.get("bloqueios") or []
    elif a.de_arquivo:
        for arq in a.de_arquivo:
            txt = Path(arq).read_text(encoding="utf-8")
            objs = ler_html(txt) if txt.lstrip().startswith("<") else ler_resposta(txt)
            guardar(extrair_anuncios(objs), Path(arq).stem, paises[0])
        termos = termos or [Path(x).stem for x in a.de_arquivo]
    else:
        if a.fonte == "api":
            chave = os.environ.get("SCRAPECREATORS_API_KEY", "").strip()
            if not chave:
                sys.exit("--fonte api precisa da variável SCRAPECREATORS_API_KEY (chave da ScrapeCreators). "
                         "Crie a conta em scrapecreators.com (100 créditos grátis) e defina a variável.")
            estimativa = len(paises) * (len(termos) + len(a.pagina_id)) * a.paginas_api + a.aprofundar + \
                a.aprofundar_dominio
            log(f"⚠️  Fonte API (ScrapeCreators): gasta créditos. Estimativa desta rodada: até {estimativa} "
                f"créditos ({a.paginas_api} por busca, 1 por anunciante/domínio aprofundado).")
            fonte = FonteAPI(chave, a.paginas_api)
        else:
            fonte = Biblioteca(visivel=a.visivel, sessao=sessao, pausa=cfg["pausa_segundos"])
        pausa_buscas = 1.0 if a.fonte == "api" else cfg["pausa_segundos"]
        try:
            for p in paises:
                for t in termos:
                    log(f"→ [{p}] {t}")
                    lista, total, bloq = fonte.buscar(t, p, a.midia, rolagens)
                    log(f"   {len(lista)} anúncios lidos" + (f" de ~{total}" if total else ""))
                    totais_busca[f"[{p}] {t}"] = total
                    if bloq:
                        bloqueios.append(f"[{p}] {t}")
                        log("   ! bloqueado/pediu login" if a.fonte != "api" else "   ! API parou")
                    guardar(lista, t, p)
                    time.sleep(pausa_buscas + random.uniform(0.5, 2))
                for pid in a.pagina_id:
                    log(f"→ [{p}] anunciante {pid}")
                    lista, total, bloq = fonte.pagina(pid, p, max(rolagens, 15))
                    ativos_por_pagina[pid] = total or len(lista)
                    guardar(lista, f"anunciante {pid}", p)

            if (a.aprofundar or a.aprofundar_dominio) and anuncios:
                previa, _ = analisar(list(anuncios.values()), cfg, sinais, {}, a.incluir_tudo, a.sem_x1)
                alvo = []
                for r in previa:
                    for pid in r["page_ids"].split(","):
                        if pid and pid not in ativos_por_pagina and pid not in alvo:
                            alvo.append(pid)
                    if len(alvo) >= a.aprofundar:
                        break
                for pid in alvo[:a.aprofundar]:
                    pais_pid = next((x["_pais"] for x in anuncios.values() if x["page_id"] == pid), paises[0])
                    log(f"→ aprofundando anunciante {pid}")
                    lista, total, _ = fonte.pagina(pid, pais_pid, 2)
                    ativos_por_pagina[pid] = total or len(lista)
                    log(f"   {ativos_por_pagina[pid]} anúncios ativos na conta")
                    time.sleep(pausa_buscas)
                # conta a oferta inteira: busca o domínio da página de vendas (pega afiliados e outras contas)
                feitos = 0
                for r in previa:
                    if feitos >= a.aprofundar_dominio:
                        break
                    dom = r["oferta"]
                    if ":" in dom or "/" in dom or any(dom == c or dom.endswith("." + c)
                                                      for c in sinais.get("dominios_compartilhados", [])):
                        continue  # X1, página sem domínio ou domínio compartilhado: a contagem misturaria produtos
                    pais_d = r["paises"].split(",")[0].strip() or paises[0]
                    log(f"→ contando anúncios do domínio {dom}")
                    lista, total, _ = fonte.buscar(dom, pais_d, "all", 3)
                    contas = {x["page_id"] for x in lista if x["page_id"]}
                    por_dominio[dom] = {"anuncios": total or len(lista), "anunciantes": len(contas),
                                        "lidos": len(lista)}
                    log(f"   ~{por_dominio[dom]['anuncios']} anúncios no domínio, {len(contas)} anunciantes")
                    feitos += 1
                    time.sleep(pausa_buscas)
        finally:
            fonte.fechar()
        if a.fonte == "api":
            log(f"   créditos gastos: {fonte.creditos_gastos} · restantes: {fonte.creditos_restantes}"
                + (f" · {fonte.erro_fatal}" if fonte.erro_fatal else ""))
            if fonte.erro_fatal:
                bloqueios.append("API: " + fonte.erro_fatal)

    lista_ads = list(anuncios.values())
    linhas, descartadas = analisar(lista_ads, cfg, sinais, ativos_por_pagina, a.incluir_tudo, a.sem_x1, por_dominio)
    aplicar_historico(linhas, PASTA_TRABALHO / "historico.json")

    nome = slug(termos[0] if termos else ("anunciante-" + a.pagina_id[0]))
    pasta = Path(a.saida) if a.saida else PASTA_TRABALHO / "mineracoes" / f"{datetime.now():%Y-%m-%d_%H%M}-{nome}"
    escrever(pasta, linhas, descartadas, lista_ads, termos or a.pagina_id, paises, bloqueios, ativos_por_pagina,
             por_dominio, a.fonte)
    if not a.reanalisar:
        registrar_termos(termos, paises, lista_ads, linhas, totais_busca, PASTA_TRABALHO / "termos-rendimento.json")
    thumbs = baixar_thumbs(linhas[:10], pasta / "thumbs") if a.baixar_thumbs else []

    resumo = {
        "pasta": str(pasta),
        "anuncios_lidos": len(lista_ads),
        "ofertas": len(linhas),
        "bloqueios": bloqueios,
        "temperaturas": dict(Counter(r["temperatura"] for r in linhas)),
        "ranking": [{k: r[k] for k in ("rank", "paginas", "dominio", "anuncios_estimados", "ativos_no_anunciante",
                                       "temperatura", "score", "dias_max", "novos_7d", "precos", "checkout",
                                       "motivo_temperatura", "variacao_desde_ultima", "alerta", "landing",
                                       "biblioteca_anunciante", "anuncios_no_dominio", "anunciantes_no_dominio",
                                       "x1", "tipo_landing")} for r in linhas[:10]],
    }
    if thumbs:
        resumo["thumbs"] = {"pasta": str(pasta / "thumbs"), "arquivos": thumbs,
                            "aviso": "só para estudar o padrão visual; nunca reutilize nem suba como seu"}
    print(json.dumps(resumo, ensure_ascii=False, indent=1))
    if not lista_ads and not a.de_arquivo:
        log("\nNenhum anúncio lido. Se a Meta pediu login: rode com --login uma vez. "
            "Se continuar, use --so-links e abra as buscas no navegador.")


if __name__ == "__main__":
    main()
