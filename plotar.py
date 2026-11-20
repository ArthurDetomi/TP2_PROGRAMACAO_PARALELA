#!/usr/bin/env python3
"""
plotar.py - Gerador de gráficos e tabelas para o relatório.

Lê:
    resultados_benchmark.json               (bench.py --bench)
    perfis/gprof/entrada{N}_t{N}.txt        (bench.py --gprof)
    perfis/cachegrind/entrada{N}_t{N}_resumo.txt  (bench.py --cachegrind)

Gera:
    graficos/tempo_linear_vs_paralelo.png
    graficos/speedup.png
    graficos/eficiencia.png
    graficos/gprof_distribuicao.png
    graficos/cache_D1mr.png
    graficos/cache_taxa_D1mr.png
    perfis/gprof/tabela_resumo.csv
    perfis/cachegrind/tabela_resumo.csv

Uso: python3 plotar.py
"""

import json
import os
import re
import csv
import glob

try:
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    import numpy as np
    HAS_MPL = True
except ImportError:
    HAS_MPL = False
    print("[aviso] matplotlib não instalado. pip install matplotlib")

THREADS      = [2, 4, 8, 16]
DIR_GPROF    = 'perfis/gprof'
DIR_CG       = 'perfis/cachegrind'
DIR_GRAF     = 'graficos'
JSON_BENCH   = 'resultados_benchmark.json'


# ---------- Parsers ----------
def parse_gprof(path):
    """Parse flat profile do gprof -> {func: {pct, self_sec, calls}}."""
    result = {}
    in_flat = False
    with open(path) as f:
        for line in f:
            if 'Flat profile' in line:
                in_flat = True
                continue
            if 'Call graph' in line:
                break
            if not in_flat:
                continue
            parts = line.split()
            if len(parts) < 2 or not parts[0][0].isdigit():
                continue
            try:
                pct      = float(parts[0])
                self_sec = float(parts[2])
            except (ValueError, IndexError):
                continue
            calls = None
            for p in parts[3:-1]:
                if p.isdigit():
                    calls = int(p)
                    break
            result[parts[-1]] = {'pct': pct, 'self_sec': self_sec, 'calls': calls}
    return result


def parse_cachegrind_resumo(path):
    """Parse cg_annotate default output -> {'functions': {...}, 'total': {...}}."""
    result = {'functions': {}, 'total': None}
    with open(path) as f:
        lines = f.readlines()

    header_idx = None
    for i, line in enumerate(lines):
        if 'file:function' in line:
            header_idx = i
            break
    if header_idx is None:
        return result

    for line in lines[header_idx + 1:]:
        if '---' in line or not line.strip():
            continue
        parts = line.split()
        if len(parts) < 10:
            continue
        try:
            nums = [int(p.replace(',', '')) for p in parts[:-1]]
        except ValueError:
            continue
        if len(nums) < 9:
            continue
        entry = {
            'Ir': nums[0], 'I1mr': nums[1], 'ILmr': nums[2],
            'Dr': nums[3], 'D1mr': nums[4], 'DLmr': nums[5],
            'Dw': nums[6], 'D1mw': nums[7], 'DLmw': nums[8],
        }
        name = parts[-1]
        if name == 'total':
            result['total'] = entry
        else:
            result['functions'][name] = entry
    return result


def nome_curto(e):
    return e.replace('.txt', '')


def entradas_unicas(d):
    """Extrai entradas únicas do dicionário com chaves 'entradaN_tT'."""
    return sorted(set(k.rsplit('_t', 1)[0] for k in d))


# ---------- Gráficos de benchmark ----------
def plot_tempo(dados):
    entradas = sorted(dados.keys())
    fig, axs = plt.subplots(1, len(entradas),
                             figsize=(4 * len(entradas), 5))
    if len(entradas) == 1:
        axs = [axs]

    colors = ['#444444'] + list(plt.cm.viridis(np.linspace(0.2, 0.9, len(THREADS))))

    for ax, entrada in zip(axs, entradas):
        d = dados[entrada]
        labels = ['Linear'] + [f't={t}' for t in THREADS]
        values = [d['linear']] + [d['paralelo'].get(str(t), 0) for t in THREADS]
        bars = ax.bar(labels, values, color=colors)
        for bar, val in zip(bars, values):
            if val > 0:
                ax.text(bar.get_x() + bar.get_width()/2, bar.get_height(),
                        f'{val:.4f}', ha='center', va='bottom',
                        fontsize=6, rotation=45)
        ax.set_title(nome_curto(entrada))
        ax.set_ylabel('Tempo (s)')
        ax.tick_params(axis='x', rotation=45, labelsize=8)
        ax.grid(True, axis='y', alpha=0.3)

    plt.suptitle('Tempo de Execução: Linear vs Paralelo')
    plt.tight_layout()
    out = f'{DIR_GRAF}/tempo_linear_vs_paralelo.png'
    plt.savefig(out, dpi=120, bbox_inches='tight')
    plt.close()
    print(f"[+] {out}")


def _barras_por_thread(dados, ylabel, titulo, calc_valor, out_name,
                       ref_linha=None, ref_label=None):
    """Helper para speedup / eficiência (barras agrupadas por entrada)."""
    entradas = sorted(dados.keys())
    x = np.arange(len(entradas))
    n = len(THREADS)
    width = 0.8 / n
    colors = plt.cm.viridis(np.linspace(0.2, 0.9, n))

    fig, ax = plt.subplots(figsize=(12, 6))
    for i, t in enumerate(THREADS):
        vals = [calc_valor(dados[e], t) for e in entradas]
        offset = -0.4 + width/2 + i * width
        bars = ax.bar(x + offset, vals, width, label=f'{t} threads', color=colors[i])
        for bar, val in zip(bars, vals):
            if val > 0:
                ax.text(bar.get_x() + bar.get_width()/2, bar.get_height(),
                        f'{val:.2f}', ha='center', va='bottom', fontsize=7)

    if ref_linha is not None:
        ax.axhline(y=ref_linha, color='k', linestyle='--', alpha=0.4,
                   label=ref_label)

    ax.set_xticks(x)
    ax.set_xticklabels([nome_curto(e) for e in entradas])
    ax.set_ylabel(ylabel)
    ax.set_title(titulo)
    ax.legend(title='Threads')
    ax.grid(True, axis='y', alpha=0.3)
    plt.tight_layout()
    out = f'{DIR_GRAF}/{out_name}'
    plt.savefig(out, dpi=120)
    plt.close()
    print(f"[+] {out}")


def plot_speedup(dados):
    def calc(d, t):
        tp = d['paralelo'].get(str(t))
        return d['linear'] / tp if tp else 0
    _barras_por_thread(dados,
        ylabel='Speedup (T_linear / T_paralelo)',
        titulo='Speedup do Paralelo',
        calc_valor=calc,
        out_name='speedup.png')


def plot_eficiencia(dados):
    def calc(d, t):
        tp = d['paralelo'].get(str(t))
        return (d['linear'] / tp / t) if tp else 0
    _barras_por_thread(dados,
        ylabel='Eficiência (Speedup / Threads)',
        titulo='Eficiência do Paralelo',
        calc_valor=calc,
        out_name='eficiencia.png',
        ref_linha=1.0, ref_label='Ideal (1.0)')


# ---------- Gráficos de gprof ----------
def plot_gprof_distribuicao(gprof_data):
    entradas = entradas_unicas(gprof_data)

    # Top funções por % total
    func_total = {}
    for data in gprof_data.values():
        for fname, fvals in data.items():
            func_total[fname] = func_total.get(fname, 0) + fvals['pct']
    top_funcs = [f for f, p in sorted(func_total.items(), key=lambda x: -x[1])
                 if p > 1][:5]
    cores = plt.cm.tab10(np.linspace(0, 1, max(len(top_funcs), 1)))

    configs = []          # [(entrada, t)]
    x_pos, x_lab = [], []
    pos = 0
    for entrada in entradas:
        for t in THREADS:
            if f'{entrada}_t{t}' in gprof_data:
                configs.append((entrada, t))
                x_pos.append(pos)
                x_lab.append(f'{entrada}\nt={t}')
                pos += 1
        pos += 0.5

    fig, ax = plt.subplots(figsize=(14, 6))
    bottom = np.zeros(len(configs))

    for fname, color in zip(top_funcs, cores):
        vals = []
        for entrada, t in configs:
            data = gprof_data[f'{entrada}_t{t}']
            pct = 0
            for f, v in data.items():
                if fname in f:
                    pct = max(pct, v['pct'])
            vals.append(pct)
        arr = np.array(vals)
        ax.bar(x_pos, arr, bottom=bottom, label=fname, color=color)
        bottom += arr

    ax.bar(x_pos, np.maximum(0, 100 - bottom), bottom=bottom,
           label='outros', color='#cccccc')

    ax.set_xticks(x_pos)
    ax.set_xticklabels(x_lab, fontsize=7, rotation=45, ha='right')
    ax.set_ylabel('% do CPU time total')
    ax.set_title('Distribuição do CPU time por função (gprof)')
    ax.legend(loc='upper right', fontsize=8)
    ax.grid(True, axis='y', alpha=0.3)
    plt.tight_layout()
    out = f'{DIR_GRAF}/gprof_distribuicao.png'
    plt.savefig(out, dpi=120, bbox_inches='tight')
    plt.close()
    print(f"[+] {out}")


# ---------- Gráficos de cachegrind ----------
def _barras_cache(cg_data, calc, ylabel, titulo, out_name, log=False):
    entradas = entradas_unicas(cg_data)
    x = np.arange(len(entradas))
    n = len(THREADS)
    width = 0.8 / n
    colors = plt.cm.viridis(np.linspace(0.2, 0.9, n))

    fig, ax = plt.subplots(figsize=(12, 6))
    for i, t in enumerate(THREADS):
        vals = []
        for entrada in entradas:
            data = cg_data.get(f'{entrada}_t{t}', {})
            if data.get('total'):
                m = data['total']
            else:
                f = data.get('functions', {})
                m = {k: sum(v.get(k, 0) for v in f.values())
                     for k in ('Ir', 'D1mr', 'D1mw')}
            vals.append(calc(m))
        offset = -0.4 + width/2 + i * width
        ax.bar(x + offset, vals, width, label=f'{t} threads', color=colors[i])

    ax.set_xticks(x)
    ax.set_xticklabels(entradas)
    ax.set_ylabel(ylabel)
    ax.set_title(titulo)
    ax.legend(title='Threads')
    ax.grid(True, axis='y', alpha=0.3)
    if log:
        ax.set_yscale('log')
    plt.tight_layout()
    out = f'{DIR_GRAF}/{out_name}'
    plt.savefig(out, dpi=120)
    plt.close()
    print(f"[+] {out}")


def plot_cache_D1mr(cg_data):
    _barras_cache(cg_data,
        calc=lambda m: max(m['D1mr'], 1),
        ylabel='D1mr (data read misses L1)',
        titulo='Cache L1 — misses de leitura (D1mr), escala log',
        out_name='cache_D1mr.png', log=True)


def plot_cache_taxa(cg_data):
    _barras_cache(cg_data,
        calc=lambda m: (m['D1mr'] / m['Ir'] * 100) if m['Ir'] > 0 else 0,
        ylabel='Taxa de miss L1 (%) = D1mr / Ir × 100',
        titulo='Taxa de miss L1 (leitura) — quanto menor, melhor',
        out_name='cache_taxa_D1mr.png')


# ---------- Tabelas CSV ----------
def gerar_tabela_gprof(gprof_data):
    out = f'{DIR_GPROF}/tabela_resumo.csv'
    rows = []
    for entrada in entradas_unicas(gprof_data):
        for t in THREADS:
            data = gprof_data.get(f'{entrada}_t{t}')
            if not data:
                continue
            def pct(nome):
                for f, v in data.items():
                    if nome in f:
                        return v['pct']
                return 0.0
            def calls(nome):
                for f, v in data.items():
                    if nome in f:
                        return v['calls'] or 0
                return 0
            qtd = pct('quantidade_vizinho')
            wrk = pct('worker')
            bar = pct('barrier')
            rows.append({
                'entrada': entrada, 'threads': t,
                'get_quantidade_vizinho_pct': f'{qtd:.2f}',
                'worker_pct': f'{wrk:.2f}',
                'pthread_barrier_wait_pct': f'{bar:.2f}',
                'outros_pct': f'{max(0, 100 - qtd - wrk - bar):.2f}',
                'get_qtd_calls': calls('quantidade_vizinho'),
            })

    if not rows:
        return
    with open(out, 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=rows[0].keys())
        w.writeheader(); w.writerows(rows)
    print(f"[+] {out} ({len(rows)} linhas)\n")

    print("--- TABELA GPROF (% do CPU time por função) ---")
    print(f"{'Entrada':<12} {'T':>3} {'get_qtd%':>10} {'worker%':>9} "
          f"{'barrier%':>10} {'outros%':>9}")
    for r in rows:
        print(f"{r['entrada']:<12} {r['threads']:>3} "
              f"{r['get_quantidade_vizinho_pct']:>10} {r['worker_pct']:>9} "
              f"{r['pthread_barrier_wait_pct']:>10} {r['outros_pct']:>9}")


def gerar_tabela_cachegrind(cg_data):
    out = f'{DIR_CG}/tabela_resumo.csv'
    rows = []
    for entrada in entradas_unicas(cg_data):
        for t in THREADS:
            data = cg_data.get(f'{entrada}_t{t}')
            if not data:
                continue
            if data.get('total'):
                m = data['total']
            else:
                f = data.get('functions', {})
                m = {k: sum(v.get(k, 0) for v in f.values())
                     for k in ('Ir', 'D1mr', 'D1mw', 'DLmr', 'DLmw')}
            ir = m['Ir']
            rows.append({
                'entrada': entrada, 'threads': t,
                'Ir': ir,
                'D1mr': m['D1mr'], 'D1mw': m['D1mw'],
                'DLmr': m['DLmr'], 'DLmw': m['DLmw'],
                'D1mr_Ir_pct': f"{(m['D1mr'] / ir * 100) if ir else 0:.4f}",
                'D1mw_Ir_pct': f"{(m['D1mw'] / ir * 100) if ir else 0:.4f}",
            })

    if not rows:
        return
    with open(out, 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=rows[0].keys())
        w.writeheader(); w.writerows(rows)
    print(f"\n[+] {out} ({len(rows)} linhas)\n")

    print("--- TABELA CACHEGRIND (totais por configuração) ---")
    print(f"{'Entrada':<12} {'T':>3} {'Ir':>14} {'D1mr':>12} "
          f"{'D1mw':>12} {'D1mr/Ir%':>10}")
    for r in rows:
        print(f"{r['entrada']:<12} {r['threads']:>3} {r['Ir']:>14,} "
              f"{r['D1mr']:>12,} {r['D1mw']:>12,} {r['D1mr_Ir_pct']:>10}")


# ---------- main ----------
def main():
    os.makedirs(DIR_GRAF, exist_ok=True)
    print("=" * 62)
    print("GERADOR DE GRÁFICOS E TABELAS")
    print("=" * 62)

    if not os.path.exists(JSON_BENCH):
        print(f"[erro] {JSON_BENCH} não encontrado. Rode bench.py --bench.")
        return
    with open(JSON_BENCH) as f:
        dados_bench = json.load(f)
    print(f"[+] {JSON_BENCH} carregado ({len(dados_bench)} entradas)")

    gprof_data = {}
    if os.path.isdir(DIR_GPROF):
        for path in glob.glob(f'{DIR_GPROF}/entrada*_t*.txt'):
            m = re.match(r'(entrada\d+)_t(\d+)\.txt$', os.path.basename(path))
            if m:
                gprof_data[f'{m.group(1)}_t{m.group(2)}'] = parse_gprof(path)
        print(f"[+] gprof: {len(gprof_data)} arquivos parseados")
    else:
        print(f"[aviso] {DIR_GPROF}/ não encontrado (rode bench.py --gprof)")

    cg_data = {}
    if os.path.isdir(DIR_CG):
        for path in glob.glob(f'{DIR_CG}/entrada*_t*_resumo.txt'):
            m = re.match(r'(entrada\d+)_t(\d+)_resumo\.txt$', os.path.basename(path))
            if m:
                cg_data[f'{m.group(1)}_t{m.group(2)}'] = parse_cachegrind_resumo(path)
        print(f"[+] cachegrind: {len(cg_data)} arquivos parseados")
    else:
        print(f"[aviso] {DIR_CG}/ não encontrado (rode bench.py --cachegrind)")
    print()

    if HAS_MPL:
        plot_tempo(dados_bench)
        plot_speedup(dados_bench)
        plot_eficiencia(dados_bench)
        if gprof_data:
            plot_gprof_distribuicao(gprof_data)
        if cg_data:
            plot_cache_D1mr(cg_data)
            plot_cache_taxa(cg_data)
    else:
        print("[aviso] matplotlib ausente; pulando gráficos\n")

    if gprof_data:
        gerar_tabela_gprof(gprof_data)
    if cg_data:
        gerar_tabela_cachegrind(cg_data)

    print("\n[+] Concluído.")


if __name__ == '__main__':
    main()