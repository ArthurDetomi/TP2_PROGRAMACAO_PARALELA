#!/usr/bin/env python3
"""
cache_tabela.py - Tabela de cache hits/misses/taxa por (entrada × threads).

Lê perfis/cachegrind/entrada*_t*_resumo.txt e produz:
    - 3 tabelas no terminal
    - perfis/cachegrind/tabela_cache.csv
    - perfis/cachegrind/tabela_cache.md

Fórmulas (cachegrind só dá os misses; hits são derivados):
    L1D: acessos = Dr + Dw;  misses = D1mr + D1mw;  hits = acessos − misses
    LL:  acessos = D1mr + D1mw (toda leitura que errou a L1 vai para LL);
         misses = DLmr + DLmw;  hits = acessos − misses
    I1:  acessos = Ir;  misses = I1mr;  hits = Ir − I1mr

Uso: python3 cache_tabela.py
"""

import glob
import os
import re
import csv

DIR_CG   = 'perfis/cachegrind'
THREADS  = [2, 4, 8, 16]
ENTRADAS = ['entrada1', 'entrada2', 'entrada3', 'entrada4']
KEYS     = ['Ir', 'I1mr', 'ILmr', 'Dr', 'D1mr', 'DLmr', 'Dw', 'D1mw', 'DLmw']


def parse_resumo(path):
    """Retorna os 9 contadores. Usa linha 'total' se existir; senão soma funções."""
    soma = {k: 0 for k in KEYS}
    total_explicito = None
    in_funcs = False
    with open(path) as f:
        for line in f:
            if '---' in line:
                continue
            if 'file:function' in line:
                in_funcs = True
                continue
            parts = line.split()
            if len(parts) < 10:
                continue
            try:
                nums = [int(p.replace(',', '')) for p in parts[:9]]
            except ValueError:
                continue
            tail = ' '.join(parts[9:]).upper()
            if 'TOTAL' in tail:
                total_explicito = dict(zip(KEYS, nums))
            elif in_funcs:
                for k, v in zip(KEYS, nums):
                    soma[k] += v
    return total_explicito if total_explicito else soma


def calc(t):
    dr, d1mr, dlmr = t['Dr'],   t['D1mr'], t['DLmr']
    dw, d1mw, dlmw = t['Dw'],   t['D1mw'], t['DLmw']
    ir, i1mr       = t['Ir'],   t['I1mr']

    d_ac  = dr + dw
    d_mis = d1mr + d1mw
    d_hit = d_ac - d_mis
    ll_ac = d1mr + d1mw
    ll_mis = dlmr + dlmw
    ll_hit = ll_ac - ll_mis

    def safe(a, b): return (a / b * 100) if b else 0.0

    return {
        # L1D total
        'L1D_acessos':  d_ac,   'L1D_hits':  d_hit,  'L1D_misses':  d_mis,
        'L1D_hit_pct':  safe(d_hit, d_ac), 'L1D_miss_pct': safe(d_mis, d_ac),
        # L1D leitura
        'Rd_acessos':   dr,     'Rd_hits':   dr - d1mr,
        'Rd_misses':    d1mr,   'Rd_hit_pct':  safe(dr - d1mr, dr),
        'Rd_miss_pct':  safe(d1mr, dr),
        # L1D escrita
        'Wr_acessos':   dw,     'Wr_hits':   dw - d1mw,
        'Wr_misses':    d1mw,   'Wr_hit_pct':  safe(dw - d1mw, dw),
        'Wr_miss_pct':  safe(d1mw, dw),
        # Last level (LLC)
        'LL_acessos':   ll_ac,  'LL_hits':  ll_hit,  'LL_misses': ll_mis,
        'LL_hit_pct':   safe(ll_hit, ll_ac), 'LL_miss_pct': safe(ll_mis, ll_ac),
        'LL_miss_vs_L1_pct': safe(ll_mis, d_mis),   # % dos L1 misses que também erram LL
        # Instruções
        'I1_acessos':   ir,     'I1_hits':   ir - i1mr,  'I1_misses': i1mr,
        'I1_hit_pct':   safe(ir - i1mr, ir), 'I1_miss_pct': safe(i1mr, ir),
    }


def main():
    arquivos = {}
    for path in glob.glob(f'{DIR_CG}/entrada*_t*_resumo.txt'):
        m = re.match(r'(entrada\d+)_t(\d+)_resumo\.txt$', os.path.basename(path))
        if m:
            arquivos[(m.group(1), int(m.group(2)))] = path

    if not arquivos:
        print(f"[erro] Nenhum arquivo em {DIR_CG}/")
        print("        Rode antes: python3 bench.py --cachegrind")
        return

    rows = []
    for entrada in ENTRADAS:
        for t in THREADS:
            key = (entrada, t)
            if key not in arquivos:
                continue
            raw = parse_resumo(arquivos[key])
            rows.append({'entrada': entrada, 'threads': t, **raw, **calc(raw)})

    if not rows:
        print("[erro] Nenhuma combinação encontrada")
        return

    sep = "=" * 120

    # ---------- TABELA 1: L1D total ----------
    print(sep)
    print("TABELA 1 — L1 DATA CACHE (leitura + escrita)")
    print(sep)
    print(f"{'Entrada':<10} {'T':>3} | "
          f"{'Acessos':>14} {'Hits':>14} {'Misses':>13} | "
          f"{'Hit%':>8} {'Miss%':>8}")
    print("-" * 120)
    for r in rows:
        print(f"{r['entrada']:<10} {r['threads']:>3} | "
              f"{r['L1D_acessos']:>14,} {r['L1D_hits']:>14,} {r['L1D_misses']:>13,} | "
              f"{r['L1D_hit_pct']:>7.2f}% {r['L1D_miss_pct']:>7.2f}%")

    # ---------- TABELA 2: L1D leitura vs escrita ----------
    print("\n" + sep)
    print("TABELA 2 — L1 DATA CACHE: LEITURA vs ESCRITA")
    print(sep)
    print(f"{'Entrada':<10} {'T':>3} | "
          f"{'Rd acessos':>13} {'Rd misses':>11} {'Rd miss%':>10} | "
          f"{'Wr acessos':>13} {'Wr misses':>11} {'Wr miss%':>10}")
    print("-" * 120)
    for r in rows:
        print(f"{r['entrada']:<10} {r['threads']:>3} | "
              f"{r['Rd_acessos']:>13,} {r['Rd_misses']:>11,} {r['Rd_miss_pct']:>9.2f}% | "
              f"{r['Wr_acessos']:>13,} {r['Wr_misses']:>11,} {r['Wr_miss_pct']:>9.2f}%")

    # ---------- TABELA 3: LL + I1 ----------
    print("\n" + sep)
    print("TABELA 3 — LAST LEVEL (LL) e L1 INSTRUCTION (I1)")
    print(sep)
    print(f"{'Entrada':<10} {'T':>3} | "
          f"{'LL acessos':>13} {'LL misses':>11} {'LL miss%':>9} {'LLmiss/L1miss%':>15} | "
          f"{'I1 acessos':>13} {'I1 misses':>11} {'I1 miss%':>9}")
    print("-" * 120)
    for r in rows:
        print(f"{r['entrada']:<10} {r['threads']:>3} | "
              f"{r['LL_acessos']:>13,} {r['LL_misses']:>11,} "
              f"{r['LL_miss_pct']:>8.2f}% {r['LL_miss_vs_L1_pct']:>14.2f}% | "
              f"{r['I1_acessos']:>13,} {r['I1_misses']:>11,} {r['I1_miss_pct']:>8.3f}%")

    # ---------- RESUMO: variação t=2 → t=16 ----------
    print("\n" + sep)
    print("RESUMO — variação da taxa de miss L1 entre t=2 e t=16")
    print(sep)
    for entrada in ENTRADAS:
        rs = [r for r in rows if r['entrada'] == entrada]
        r2  = next((r for r in rs if r['threads'] == 2),  None)
        r16 = next((r for r in rs if r['threads'] == 16), None)
        if not (r2 and r16):
            continue
        d_miss = r16['L1D_miss_pct'] - r2['L1D_miss_pct']
        d_hit  = r16['L1D_hit_pct']  - r2['L1D_hit_pct']
        sinal  = '+' if d_miss >= 0 else ''
        print(f"  {entrada:<10}  miss%: {r2['L1D_miss_pct']:6.2f}% → "
              f"{r16['L1D_miss_pct']:6.2f}%  (Δ = {sinal}{d_miss:+.3f} p.p.)   |   "
              f"hit%: {r2['L1D_hit_pct']:6.2f}% → {r16['L1D_hit_pct']:6.2f}%  "
              f"(Δ = {'+' if d_hit >= 0 else ''}{d_hit:+.3f} p.p.)")

    # ---------- CSV ----------
    csv_path = f'{DIR_CG}/tabela_cache.csv'
    campos = ['entrada', 'threads'] + KEYS + [
        'L1D_acessos', 'L1D_hits', 'L1D_misses', 'L1D_hit_pct', 'L1D_miss_pct',
        'Rd_acessos', 'Rd_hits', 'Rd_misses', 'Rd_hit_pct', 'Rd_miss_pct',
        'Wr_acessos', 'Wr_hits', 'Wr_misses', 'Wr_hit_pct', 'Wr_miss_pct',
        'LL_acessos', 'LL_hits', 'LL_misses', 'LL_hit_pct', 'LL_miss_pct',
        'LL_miss_vs_L1_pct',
        'I1_acessos', 'I1_hits', 'I1_misses', 'I1_hit_pct', 'I1_miss_pct',
    ]
    with open(csv_path, 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=campos)
        w.writeheader()
        for r in rows:
            w.writerow({k: r[k] for k in campos})
    print(f"\n[+] CSV: {csv_path}")

    # ---------- Markdown ----------
    md_path = f'{DIR_CG}/tabela_cache.md'
    with open(md_path, 'w') as f:
        f.write("# Tabela de Cache\n\n## L1 Data — total\n\n")
        f.write("| Entrada | T | Acessos | Hits | Misses | Hit% | Miss% |\n")
        f.write("|---|---:|---:|---:|---:|---:|---:|\n")
        for r in rows:
            f.write(f"| {r['entrada']} | {r['threads']} | "
                    f"{r['L1D_acessos']:,} | {r['L1D_hits']:,} | {r['L1D_misses']:,} | "
                    f"{r['L1D_hit_pct']:.2f}% | {r['L1D_miss_pct']:.2f}% |\n")
        f.write("\n## L1 Data — leitura vs escrita\n\n")
        f.write("| Entrada | T | Rd ac. | Rd hit | Rd miss | Rd miss% | Wr ac. | Wr hit | Wr miss | Wr miss% |\n")
        f.write("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|\n")
        for r in rows:
            f.write(f"| {r['entrada']} | {r['threads']} | "
                    f"{r['Rd_acessos']:,} | {r['Rd_hits']:,} | {r['Rd_misses']:,} | {r['Rd_miss_pct']:.2f}% | "
                    f"{r['Wr_acessos']:,} | {r['Wr_hits']:,} | {r['Wr_misses']:,} | {r['Wr_miss_pct']:.2f}% |\n")
        f.write("\n## LL (LLC) e I1 (instruções)\n\n")
        f.write("| Entrada | T | LL ac. | LL misses | LL miss% | LLmiss/L1miss | I1 ac. | I1 miss | I1 miss% |\n")
        f.write("|---|---:|---:|---:|---:|---:|---:|---:|---:|\n")
        for r in rows:
            f.write(f"| {r['entrada']} | {r['threads']} | "
                    f"{r['LL_acessos']:,} | {r['LL_misses']:,} | {r['LL_miss_pct']:.2f}% | "
                    f"{r['LL_miss_vs_L1_pct']:.2f}% | "
                    f"{r['I1_acessos']:,} | {r['I1_misses']:,} | {r['I1_miss_pct']:.3f}% |\n")
    print(f"[+] MD:  {md_path}")


if __name__ == '__main__':
    main()