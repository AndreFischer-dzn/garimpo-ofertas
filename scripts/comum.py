"""Funções compartilhadas do Garimpo de Ofertas.

Lê os dados públicos da Biblioteca de Anúncios da Meta (respostas JSON que a própria
página carrega), normaliza cada anúncio e classifica se parece infoproduto.
Sem dependências externas além do Playwright (usado só nos scripts que abrem páginas).
"""
from __future__ import annotations

import json
import re
import unicodedata
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote, urlparse

SKILL_DIR = Path(__file__).resolve().parent.parent
PASTA_TRABALHO = Path.cwd() / "garimpo"

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")

BIBLIOTECA = "https://www.facebook.com/ads/library/"


# ---------------------------------------------------------------- configuração

def _ler_json(caminho: Path) -> dict:
    with open(caminho, encoding="utf-8") as f:
        return json.load(f)


def carregar_config() -> dict:
    """Padrões da skill + ajustes do usuário em ./garimpo/config.json (se existir)."""
    cfg = _ler_json(SKILL_DIR / "config.example.json")
    usuario = PASTA_TRABALHO / "config.json"
    if usuario.exists():
        for k, v in _ler_json(usuario).items():
            if isinstance(v, dict) and isinstance(cfg.get(k), dict):
                cfg[k].update(v)
            else:
                cfg[k] = v
    return cfg


def carregar_sinais() -> dict:
    """Listas de palavras que indicam infoproduto, negócio físico, checkout etc."""
    sinais = _ler_json(SKILL_DIR / "references" / "sinais.json")
    extra = PASTA_TRABALHO / "sinais-extra.json"
    if extra.exists():
        for k, v in _ler_json(extra).items():
            if isinstance(v, list):
                sinais.setdefault(k, [])
                sinais[k] = list(dict.fromkeys(sinais[k] + v))
    return sinais


# ---------------------------------------------------------------- URLs

def url_busca(termo: str, pais: str = "BR", midia: str = "all") -> str:
    return (f"{BIBLIOTECA}?active_status=active&ad_type=all&country={pais}"
            f"&q={quote(termo)}&search_type=keyword_unordered&media_type={midia}")


def url_pagina(page_id: str, pais: str = "BR") -> str:
    return (f"{BIBLIOTECA}?active_status=active&ad_type=all&country={pais}"
            f"&view_all_page_id={page_id}&search_type=page&media_type=all")


def url_anuncio(ad_id: str) -> str:
    return f"{BIBLIOTECA}?id={ad_id}"


# ---------------------------------------------------------------- leitura do JSON da Meta

def _percorrer(obj):
    pilha = [obj]
    while pilha:
        atual = pilha.pop()
        if isinstance(atual, dict):
            yield atual
            pilha.extend(atual.values())
        elif isinstance(atual, list):
            pilha.extend(atual)


def ler_resposta(texto: str) -> list:
    """Uma resposta do /api/graphql pode ter vários JSONs, um por linha, às vezes com 'for (;;);'."""
    texto = (texto or "").strip()
    if texto.startswith("for (;;);"):
        texto = texto[9:]
    objs = []
    try:
        objs.append(json.loads(texto))
        return objs
    except ValueError:
        pass
    for linha in texto.splitlines():
        linha = linha.strip()
        if linha.startswith("for (;;);"):
            linha = linha[9:]
        if not linha:
            continue
        try:
            objs.append(json.loads(linha))
        except ValueError:
            continue
    return objs


_SCRIPT_JSON = re.compile(r"<script[^>]*type=\"application/json\"[^>]*>(.*?)</script>", re.S)


def ler_html(html: str) -> list:
    """O primeiro lote de anúncios vem embutido no HTML, em <script type="application/json">."""
    objs = []
    for bloco in _SCRIPT_JSON.findall(html or ""):
        if "ad_archive_id" not in bloco and "search_results_connection" not in bloco:
            continue
        try:
            objs.append(json.loads(bloco))
        except ValueError:
            continue
    return objs


def _texto(v) -> str:
    if isinstance(v, str):
        return v
    if isinstance(v, dict):
        return str(v.get("text") or v.get("markup", {}).get("__html", "") or "")
    return ""


def _limpar_modelo(s: str) -> str:
    # anúncios dinâmicos trazem "{{product.name}}" no lugar do texto
    return "" if "{{" in s and "}}" in s else s


def normalizar(d: dict) -> dict:
    snap = d.get("snapshot") or {}
    cards = snap.get("cards") or []
    textos = [_texto(snap.get("body")), _texto(snap.get("title")), _texto(snap.get("link_description")),
              _texto(snap.get("caption"))]
    for c in cards:
        textos += [_texto(c.get("body")), _texto(c.get("title")), _texto(c.get("link_description"))]
    texto = "\n".join(t for t in (_limpar_modelo(x).strip() for x in textos) if t)
    link = snap.get("link_url") or next((c.get("link_url") for c in cards if c.get("link_url")), "") or ""

    videos = snap.get("videos") or [v for c in cards for v in (c.get("videos") or [])]
    imagens = snap.get("images") or []
    if not videos:
        videos = [c for c in cards if c.get("video_hd_url") or c.get("video_sd_url")]
    if not imagens:
        imagens = [c for c in cards if c.get("original_image_url") or c.get("resized_image_url")]
    formato = (snap.get("display_format") or "").upper()
    if not formato:
        formato = "VIDEO" if videos else ("CARROSSEL" if len(cards) > 1 else ("IMAGEM" if imagens else ""))

    thumb = ""
    for v in videos:
        thumb = v.get("video_preview_image_url") or ""
        if thumb:
            break
    if not thumb:
        for i in imagens:
            thumb = i.get("resized_image_url") or i.get("original_image_url") or ""
            if thumb:
                break

    inicio = d.get("start_date") or 0
    try:
        inicio = int(inicio)
    except (TypeError, ValueError):
        inicio = 0
    return {
        "ad_id": str(d.get("ad_archive_id")),
        "page_id": str(d.get("page_id") or snap.get("page_id") or ""),
        "pagina": d.get("page_name") or snap.get("page_name") or "",
        "inicio_ts": inicio,
        "ativo": d.get("is_active", True),
        "variacoes": max(1, int(d.get("collation_count") or 1)),
        "grupo_criativo": str(d.get("collation_id") or ""),
        "plataformas": [p.lower() for p in (d.get("publisher_platform") or [])],
        "formato": formato,
        "tem_video": bool(videos) or formato == "VIDEO",
        "texto": texto,
        "cta": snap.get("cta_text") or "",
        "link": link,
        "thumb": thumb,
    }


def extrair_anuncios(objs) -> list:
    vistos = {}
    for o in objs:
        for d in _percorrer(o):
            if "ad_archive_id" in d and ("snapshot" in d or "page_id" in d):
                ad = normalizar(d)
                if ad["ad_id"] and ad["ad_id"] != "None":
                    vistos.setdefault(ad["ad_id"], ad)
    return list(vistos.values())


def extrair_total(objs):
    """Total de resultados que a Biblioteca informa (search_results_connection.count)."""
    total = None
    for o in objs:
        for d in _percorrer(o):
            conn = d.get("search_results_connection")
            if isinstance(conn, dict) and isinstance(conn.get("count"), int):
                total = conn["count"]
    return total


_TOTAL_TEXTO = re.compile(r"(?:~|cerca de\s+|aprox\w*\.?\s+)?([\d.,]+)\s*(mil\s+)?(?:resultados|results|resultado)", re.I)


def total_do_texto(texto: str):
    m = _TOTAL_TEXTO.search(texto or "")
    if not m:
        return None
    n = m.group(1).replace(".", "").replace(",", "")
    try:
        v = int(n)
    except ValueError:
        return None
    return v * 1000 if m.group(2) else v


# ---------------------------------------------------------------- texto e classificação

def sem_acento(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", s or "") if unicodedata.category(c) != "Mn").lower()


def _contem(texto_norm: str, termos) -> list:
    achados = []
    for t in termos:
        tn = sem_acento(t)
        if re.search(r"(?<![a-z0-9])" + re.escape(tn) + r"(?![a-z0-9])", texto_norm):
            achados.append(t)
    return achados


_PRECO = re.compile(
    r"(?:R\$|US\$|U\$|\$|€|£|S/\.?|COP|MXN|CLP|ARS)\s?(\d[\d.,]*\d|\d)"
    r"|(\d[\d.,]*\d|\d)\s?(?:reais|euros|dólares|dolares|dollars|USD|EUR|BRL)", re.I)


def _numero(bruto: str):
    """Entende 19,90 · 19.90 · 1.497 · 1,299.00 · 1.299,00."""
    bruto = bruto.strip(".,")
    if "," in bruto and "." in bruto:
        dec = "," if bruto.rfind(",") > bruto.rfind(".") else "."
        mil = "." if dec == "," else ","
        bruto = bruto.replace(mil, "").replace(dec, ".")
    elif "," in bruto or "." in bruto:
        sep = "," if "," in bruto else "."
        partes = bruto.split(sep)
        if len(partes) == 2 and len(partes[1]) in (1, 2):
            bruto = partes[0] + "." + partes[1]
        else:
            bruto = bruto.replace(sep, "")
    try:
        return float(bruto)
    except ValueError:
        return None


def precos(texto: str) -> list:
    valores = []
    for m in _PRECO.finditer(texto or ""):
        v = _numero(m.group(1) or m.group(2) or "")
        if v and 0 < v < 100000:
            valores.append(round(v, 2))
    return valores


def fmt_preco(v: float, moeda: str = "R$") -> str:
    if moeda == "R$":
        return f"R$ {v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"{moeda} {v:,.2f}"


GENERICOS = {"facebook.com", "fb.com", "fb.me", "instagram.com", "l.facebook.com", "m.me", "messenger.com"}


def dominio(link: str) -> str:
    try:
        host = urlparse(link).netloc.lower()
    except ValueError:
        return ""
    return host[4:] if host.startswith("www.") else host


def chave_oferta(link: str, sinais: dict) -> str:
    """Agrupa anúncios que levam para a mesma oferta. Em domínios compartilhados
    (Hotmart, Kiwify, Vercel, Linktree...) usa também o primeiro trecho do caminho."""
    host = dominio(link)
    if not host or host in GENERICOS or eh_x1(link, sinais):
        return ""
    compartilhados = sinais.get("dominios_compartilhados", [])
    if any(host == c or host.endswith("." + c) for c in compartilhados):
        partes = [p for p in urlparse(link).path.split("/") if p]
        return f"{host}/{partes[0]}" if partes else host
    return host


def eh_x1(link: str, sinais: dict) -> bool:
    host = dominio(link)
    return bool(host) and any(x == host or x in host for x in sinais.get("dominios_x1", []))


def impressao_copy(texto: str, n: int = 12) -> str:
    """Primeiras N palavras da copy, sem acento, emoji e pontuação. Páginas diferentes com a
    mesma impressão estão rodando a mesma oferta (rede de páginas / X1 sem domínio)."""
    palavras = re.findall(r"[a-z0-9]+", sem_acento(texto or ""))
    palavras = [p for p in palavras if len(p) > 2]
    return " ".join(palavras[:n]) if len(palavras) >= 5 else ""


def configurar_saida():
    """No Windows o console usa cp1252 e quebra acentos/emoji: força UTF-8."""
    import sys
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass


def checkout(link_ou_texto: str, sinais: dict) -> str:
    alvo = (link_ou_texto or "").lower()
    for nome, marcas in sinais.get("checkouts", {}).items():
        if any(m in alvo for m in marcas):
            return nome
    return ""


_RX_CACHE: dict = {}


def _rx(regex: str):
    if regex not in _RX_CACHE:
        try:
            _RX_CACHE[regex] = re.compile(regex, re.M)
        except re.error:
            _RX_CACHE[regex] = None
    return _RX_CACHE[regex]


def estrutura_copy(norm: str, sinais: dict) -> list:
    """Padrões de estrutura de copy low ticket (sinais.json -> padroes_copy). Devolve [(nome, peso)]."""
    achados = []
    for pad in sinais.get("padroes_copy", []):
        rx = _rx(pad.get("regex", ""))
        if rx and rx.search(norm):
            achados.append((pad.get("nome", "?"), float(pad.get("peso", 1))))
    return achados


def tipo_landing(link: str, sinais: dict) -> str:
    alvo = (link or "").lower()
    for t in sinais.get("tipos_landing", []):
        rx = _rx(t.get("regex", ""))
        if rx and rx.search(alvo):
            return t.get("tipo", "")
    return ""


def marca_grande(pagina: str, sinais: dict) -> str:
    nome = re.sub(r"\s+", " ", sem_acento(pagina)).strip()
    for m in sinais.get("marcas_descartar", []):
        if nome == m or (len(m) >= 6 and nome.startswith(m + " ")):
            return m
    return ""


def classificar(ad: dict, sinais: dict) -> dict:
    """Pontua se o anúncio parece infoproduto. Devolve pontos, sinais e motivo de descarte."""
    norm = sem_acento(ad["texto"] + " " + ad["cta"] + " " + ad["link"])
    host = dominio(ad["link"])
    pos = _contem(norm, sinais["infoproduto"])
    neg = _contem(norm, sinais["nao_infoproduto"])
    pts = len(pos) - 1.5 * len(neg)
    # o texto original (sem acento) mantém quebras de linha e emojis, que os padrões usam
    estrutura = estrutura_copy(sem_acento(ad["texto"]), sinais)
    if estrutura:
        pts += min(3.0, sum(peso for _, peso in estrutura))
        pos += [f"copy: {nome}" for nome, _ in estrutura]
    motivo = ""
    plat = checkout(ad["link"], sinais) or checkout(ad["texto"], sinais)
    if plat:
        pts += 3
        pos.append(f"checkout {plat}")
    x1 = eh_x1(ad["link"], sinais) or bool(_contem(norm, sinais.get("termos_x1", [])))
    if x1:
        # X1 = venda pelo WhatsApp/Direct. Muito comum no low ticket ("receba antes, pague depois").
        # Não descarta aqui: quem decide é o minerar.py (--sem-x1).
        motivo = "x1"
        if not plat:
            plat = "WhatsApp (X1)"
            if pos:  # botão de WhatsApp + pelo menos um termo de infoproduto
                pts += 1
    marca = marca_grande(ad.get("pagina", ""), sinais)
    if marca:
        motivo = f"empresa grande / marca ({marca})"
    if host and any(host.endswith(b) for b in sinais.get("dominios_descartar", [])):
        motivo = f"domínio fora do escopo ({host})"
    if _contem(norm, sinais.get("risco_alto", [])):
        ad["alerta"] = "promessa arriscada"
    pos = list(dict.fromkeys(pos))
    return {"pontos": round(pts, 1), "sinais": pos[:8], "negativos": neg[:5], "motivo": motivo,
            "checkout": plat}


_PARAMS_RASTREIO = re.compile(r"^(utm_\w+|fbclid|gclid|ttclid|xcod|sck|src|afid|campaign_id|adset_id|ad_id|"
                              r"placement|site_source_name|h_ad_id)$", re.I)


def limpar_link(link: str) -> str:
    """Tira utm_*, fbclid, {{ad.id}} e afins: sobra o endereço da página de vendas."""
    from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit
    try:
        p = urlsplit(link or "")
    except ValueError:
        return link or ""
    if not p.scheme:
        return link or ""
    q = [(k, v) for k, v in parse_qsl(p.query, keep_blank_values=True)
         if not _PARAMS_RASTREIO.match(k) and "{{" not in v]
    return urlunsplit((p.scheme, p.netloc, p.path, urlencode(q), ""))


def carregar_nichos() -> dict:
    nichos = {k: v for k, v in _ler_json(SKILL_DIR / "references" / "nichos.json").items() if not k.startswith("_")}
    extra = PASTA_TRABALHO / "nichos-extra.json"
    if extra.exists():
        for k, v in _ler_json(extra).items():
            if isinstance(v, list):
                nichos[k] = list(dict.fromkeys(nichos.get(k, []) + v))
    return nichos


def nichos_do_texto(texto: str, nichos: dict) -> list:
    norm = sem_acento(texto)
    return [n for n, termos in nichos.items() if _contem(norm, termos)]


def salvar_json(caminho: Path, dados) -> None:
    caminho.parent.mkdir(parents=True, exist_ok=True)
    caminho.write_text(json.dumps(dados, ensure_ascii=False, indent=1), encoding="utf-8")


def agora_ts() -> int:
    return int(datetime.now(timezone.utc).timestamp())


def slug(s: str, n: int = 40) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", sem_acento(s)).strip("-")
    return s[:n] or "busca"
