#!/usr/bin/env python3
"""
Calculadora de funil de infoproduto: ticket médio, margem, CPA máximo e ROAS de equilíbrio.

Uso:
  EUA (Stripe 2,9% + US$ 0,30):  python3 calc_funil.py --moeda USD --preco 37 --taxa-plataforma 0.029 --taxa-fixa 0.30 ...
  python3 calc_funil.py --preco 27 [--bump 17 --bump-taxa 0.35] [--upsell 97 --upsell-taxa 0.10] \
      [--downsell 47 --downsell-taxa 0.08] [--taxa-plataforma 0.099 --taxa-fixa 1.0] \
      [--imposto 0.06] [--reembolso 0.05] [--custo-fixo-venda 0] [--margem-alvo 0.30] \
      [--cpa-atual 25] [--json]

Taxas são frações (0.35 = 35%). A taxa de downsell vale sobre quem recusou o upsell.
"""
import argparse
import json
import sys


def calcular(a):
    vendas = 1.0
    receita_bruta = a.preco
    itens = [("Produto principal", a.preco, 1.0)]
    if a.bump:
        receita_bruta += a.bump * a.bump_taxa
        itens.append(("Order bump", a.bump, a.bump_taxa))
    if a.upsell:
        receita_bruta += a.upsell * a.upsell_taxa
        itens.append(("Upsell", a.upsell, a.upsell_taxa))
        if a.downsell:
            receita_bruta += a.downsell * a.downsell_taxa * (1 - a.upsell_taxa)
            itens.append(("Downsell", a.downsell, a.downsell_taxa * (1 - a.upsell_taxa)))

    transacoes = 1.0  # o order bump entra na mesma transação do produto principal
    transacoes +=(a.upsell_taxa if a.upsell else 0) + ((a.downsell_taxa * (1 - a.upsell_taxa)) if (a.upsell and a.downsell) else 0)
    taxas = receita_bruta * a.taxa_plataforma + a.taxa_fixa * transacoes
    impostos = receita_bruta * a.imposto
    reembolsos = receita_bruta * a.reembolso
    liquido = receita_bruta - taxas - impostos - reembolsos - a.custo_fixo_venda

    cpa_equilibrio = liquido  # gastar até isso por venda = lucro zero
    cpa_alvo = liquido - receita_bruta * a.margem_alvo
    roas_equilibrio = receita_bruta / cpa_equilibrio if cpa_equilibrio > 0 else float("inf")
    roas_alvo = receita_bruta / cpa_alvo if cpa_alvo > 0 else float("inf")

    r = {
        "itens": [{"item": n, "preco": p, "taxa_aceite": round(t, 4), "receita_por_venda": round(p * t, 2)} for n, p, t in itens],
        "ticket_medio_bruto": round(receita_bruta, 2),
        "taxas_plataforma": round(taxas, 2),
        "impostos": round(impostos, 2),
        "reembolsos": round(reembolsos, 2),
        "liquido_por_venda": round(liquido, 2),
        "cpa_equilibrio": round(cpa_equilibrio, 2),
        "roas_equilibrio": round(roas_equilibrio, 2),
        "cpa_alvo": round(cpa_alvo, 2),
        "roas_alvo": round(roas_alvo, 2),
        "margem_alvo": a.margem_alvo,
    }
    if a.cpa_atual:
        lucro = liquido - a.cpa_atual
        r["cpa_atual"] = a.cpa_atual
        r["lucro_por_venda"] = round(lucro, 2)
        r["roas_atual"] = round(receita_bruta / a.cpa_atual, 2)
        r["diagnostico"] = (
            "ESCALAR (abaixo do CPA alvo)" if a.cpa_atual <= cpa_alvo
            else "MANTER/OTIMIZAR (lucro abaixo da meta)" if a.cpa_atual <= cpa_equilibrio
            else "PREJUÍZO (acima do CPA de equilíbrio)"
        )
    return r


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--preco", type=float, required=True)
    p.add_argument("--bump", type=float, default=0)
    p.add_argument("--bump-taxa", type=float, default=0.30)
    p.add_argument("--upsell", type=float, default=0)
    p.add_argument("--upsell-taxa", type=float, default=0.10)
    p.add_argument("--downsell", type=float, default=0)
    p.add_argument("--downsell-taxa", type=float, default=0.10)
    p.add_argument("--taxa-plataforma", type=float, default=0.0899, help="ex.: Kiwify ~8,99%%, Hotmart ~9,9%%")
    p.add_argument("--taxa-fixa", type=float, default=2.49, help="taxa fixa por transação em R$")
    p.add_argument("--imposto", type=float, default=0.06, help="ex.: Simples Nacional ~6%%")
    p.add_argument("--reembolso", type=float, default=0.05)
    p.add_argument("--custo-fixo-venda", type=float, default=0, help="custo por venda (ferramentas, entrega)")
    p.add_argument("--margem-alvo", type=float, default=0.30, help="lucro desejado sobre a receita bruta")
    p.add_argument("--cpa-atual", type=float, default=0)
    p.add_argument("--moeda", choices=["BRL", "USD"], default="BRL", help="BRL (R$) ou USD ($) — só muda a formatação")
    p.add_argument("--json", action="store_true")
    a = p.parse_args()
    r = calcular(a)
    if a.json:
        print(json.dumps(r, ensure_ascii=False, indent=2))
        return
    if a.moeda == "USD":
        brl = lambda v: f"${v:,.2f}"
    else:
        brl = lambda v: f"R$ {v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    print("\n=== FUNIL ===")
    for i in r["itens"]:
        print(f"  {i['item']:<18} {brl(i['preco']):>12}  aceite {i['taxa_aceite']*100:5.1f}%  → {brl(i['receita_por_venda'])}/venda")
    print(f"\n  Ticket médio bruto ...... {brl(r['ticket_medio_bruto'])}")
    print(f"  (-) Taxas plataforma .... {brl(r['taxas_plataforma'])}")
    print(f"  (-) Impostos ............ {brl(r['impostos'])}")
    print(f"  (-) Reembolsos .......... {brl(r['reembolsos'])}")
    print(f"  = Líquido por venda ..... {brl(r['liquido_por_venda'])}")
    print("\n=== LIMITES DE TRÁFEGO ===")
    print(f"  CPA de equilíbrio ....... {brl(r['cpa_equilibrio'])}   (ROAS {r['roas_equilibrio']})")
    print(f"  CPA alvo ({int(a.margem_alvo*100)}% margem) .. {brl(r['cpa_alvo'])}   (ROAS {r['roas_alvo']})")
    if "cpa_atual" in r:
        print(f"\n  CPA atual {brl(r['cpa_atual'])} → lucro/venda {brl(r['lucro_por_venda'])} · ROAS {r['roas_atual']} · {r['diagnostico']}")
    print()


if __name__ == "__main__":
    sys.exit(main())
