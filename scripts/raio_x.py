#!/usr/bin/env python3
"""Raio-x da página de vendas: preço, checkout, garantia, bônus, VSL, quiz e estrutura.

Abre cada link num navegador invisível, segue redirecionamentos e salva um resumo para a
análise. O texto completo da página fica guardado só para estudo: nunca reutilize a copy.

Exemplos:
  python raio_x.py https://exemplo.com/oferta
  python raio_x.py --da-mineracao garimpo/mineracoes/2026-12-14_1900-receitas --top 5
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from comum import PASTA_TRABALHO, UA, carregar_config, carregar_sinais, checkout, dominio, fmt_preco, precos, slug  # noqa: E402

VIDEO_PLAYERS = {"vturb": "VTurb", "converteai": "VTurb", "pandavideo": "Panda Video", "youtube": "YouTube",
                 "youtu.be": "YouTube", "vimeo": "Vimeo", "wistia": "Wistia", "vidalytics": "Vidalytics",
                 "smartplayer": "SmartPlayer", "scaleup": "ScaleUp", "bunny": "Bunny"}
QUIZ = ["inlead", "quiz", "responda", "descubra seu", "faça o teste", "teste gratuito", "pergunta 1", "etapa 1 de"]
GARANTIA = re.compile(r"garantia (?:incondicional )?de (\d{1,3}) dias|(\d{1,3})[- ]day (?:money[- ]back )?guarantee|"
                      r"garant[ií]a de (\d{1,3}) d[ií]as", re.I)
PARCELA = re.compile(r"(\d{1,2})\s?x\s?(?:de\s)?R?\$?\s?(\d+[.,]\d{2})", re.I)


def analisar_html(url_final, html, texto, links, iframes, videos, cfg, sinais):
    baixo = texto.lower()
    todos = sorted(set(precos(texto)))
    low = [p for p in todos if cfg["preco_low_min"] <= p <= cfg["preco_low_max"]]
    checkouts = sorted({c for c in (checkout(h, sinais) for h in links + [url_final]) if c})
    links_checkout = sorted({h for h in links if checkout(h, sinais)})[:10]
    players = sorted({nome for chave, nome in VIDEO_PLAYERS.items()
                      if any(chave in s for s in iframes + videos) or chave in html.lower()})
    g = GARANTIA.search(texto)
    garantia = next((x for x in g.groups() if x), "") if g else ""
    parcelas = [f"{m.group(1)}x de {m.group(2)}" for m in PARCELA.finditer(texto)][:3]
    bonus = len(re.findall(r"\bb[oô]nus\b", baixo))
    depoimentos = len(re.findall(r"depoimento|avalia[çc][ãa]o|testimonial|★★★★★|⭐⭐⭐⭐⭐", baixo))
    escassez = [t for t in ["só hoje", "últimas vagas", "oferta por tempo limitado", "o preço vai subir",
                            "contador", "termina em", "vagas limitadas", "somente hoje"] if t in baixo]
    entrega = [t for t in ["pdf", "app", "área de membros", "e-mail", "whatsapp", "telegram", "kindle",
                           "videoaulas", "planilha", "impresso"] if t in baixo]
    palavras = len(texto.split())
    if any(q in baixo for q in QUIZ) and palavras < 400:
        funil = "quiz"
    elif players and palavras < 600:
        funil = "VSL (página curta com vídeo)"
    elif palavras < 900:
        funil = "página curta"
    else:
        funil = "página longa (carta de vendas)"
    return {
        "url_final": url_final,
        "dominio": dominio(url_final),
        "funil": funil,
        "palavras": palavras,
        "precos": [fmt_preco(p, cfg["moeda"]) for p in (low or todos)[:6]],
        "parcelas": parcelas,
        "checkout": checkouts,
        "links_checkout": links_checkout,
        "video": players,
        "garantia_dias": garantia,
        "mencoes_bonus": bonus,
        "prova_social": depoimentos,
        "escassez": escassez,
        "entrega": entrega,
    }


def raio_x(urls, cfg, sinais, pasta: Path, visivel=False):
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        sys.exit("Playwright não instalado. Rode o setup da skill (scripts/setup.sh ou setup.ps1).")
    pasta.mkdir(parents=True, exist_ok=True)
    resultados = []
    with sync_playwright() as pw:
        b = pw.chromium.launch(headless=not visivel)
        ctx = b.new_context(locale="pt-BR", user_agent=UA, viewport={"width": 414, "height": 896},
                            is_mobile=True)
        for url in urls:
            print(f"→ {url}", file=sys.stderr, flush=True)
            page = ctx.new_page()
            try:
                page.goto(url, wait_until="domcontentloaded", timeout=60000)
                page.wait_for_timeout(5000)
                for _ in range(6):
                    page.mouse.wheel(0, 2500)
                    page.wait_for_timeout(600)
                html = page.content()
                texto = page.inner_text("body")
                links = page.eval_on_selector_all("a[href]", "els => els.map(e => e.href)")
                iframes = page.eval_on_selector_all("iframe[src]", "els => els.map(e => e.src)")
                videos = page.eval_on_selector_all("video, source", "els => els.map(e => e.src || '')")
                titulos = page.eval_on_selector_all("h1, h2", "els => els.map(e => e.innerText.trim()).filter(Boolean)")
                r = analisar_html(page.url, html, texto, links, iframes, videos, cfg, sinais)
                r["url_original"] = url
                r["titulos"] = titulos[:12]
                base = pasta / slug(r["dominio"] + "-" + url.split("/")[-1], 50)
                base.with_suffix(".txt").write_text(texto, encoding="utf-8")
                page.screenshot(path=str(base.with_suffix(".png")), full_page=False)
                r["arquivo_texto"] = str(base.with_suffix(".txt"))
                r["print"] = str(base.with_suffix(".png"))
            except Exception as e:
                r = {"url_original": url, "erro": str(e)[:200]}
            finally:
                page.close()
            resultados.append(r)
        b.close()
    return resultados


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("urls", nargs="*")
    ap.add_argument("--da-mineracao", help="pasta de uma mineração (lê ofertas.json)")
    ap.add_argument("--top", type=int, default=5)
    ap.add_argument("--visivel", action="store_true")
    ap.add_argument("--saida")
    a = ap.parse_args()
    cfg, sinais = carregar_config(), carregar_sinais()
    urls = list(a.urls)
    if a.da_mineracao:
        ofertas = json.loads((Path(a.da_mineracao) / "ofertas.json").read_text(encoding="utf-8"))
        urls += [o["landing"] for o in ofertas[:a.top] if o.get("landing")]
    urls = list(dict.fromkeys(urls))
    if not urls:
        ap.error("informe links ou --da-mineracao")
    pasta = Path(a.saida) if a.saida else PASTA_TRABALHO / "raio-x" / f"{datetime.now():%Y-%m-%d_%H%M}"
    res = raio_x(urls, cfg, sinais, pasta, a.visivel)
    (pasta / "raio-x.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({"pasta": str(pasta), "paginas": res}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
