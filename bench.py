#!/usr/bin/env python3
"""
Benchmark + profiling para o Jogo da Vida paralelo.

Modos:
    python3 bench.py               # benchmark + gráficos (speedup/eficiência)
    python3 bench.py --check       # verifica corretude (linear vs paralelo)
    python3 bench.py --gprof       # gprof em TODAS as entradas × threads
    python3 bench.py --cachegrind  # cachegrind em TODAS as entradas × threads
    python3 bench.py --all         # tudo acima

Saídas:
    relatorio_desempenho.png
    resultados_benchmark.json
    perfis/gprof/<entrada>_t<N>.txt                (16 arquivos)
    perfis/cachegrind/<entrada>_t<N>_resumo.txt    (16 arquivos)
    perfis/cachegrind/<entrada>_t<N>_linha.txt     (16 arquivos)

Dependências: matplotlib, gcc, make, wget, valgrind
"""

import subprocess
import re
import os
import shutil
import sys
import json
import time

# ---------- Configuração ----------
BASE_LINEAR   = './linear'
BASE_PARALELO = './paralelo'
PERFIS_DIR    = 'perfis'

ENTRADAS      = ['entrada1.txt', 'entrada2.txt', 'entrada3.txt', 'entrada4.txt']
THREADS       = [2, 4, 8, 16]
REPETICOES    = 5
TIME_REGEX    = r'Tempo Real:\s*([0-9]+[.,][0-9]+)'

# gprof: usa N_GEN original × GPROF_SCALE_GEN.
# Se o perfil de entradas pequenas ficar ruidoso (poucas amostras),
# aumente GPROF_SCALE_GEN (ex.: 10, 50).
GPROF_SCALE_GEN = 1

# cachegrind: força N_GEN reduzido em TODAS as entradas (valgrind é lento).
# 20 gerações já dá warmup suficiente para as caches.
CACHEGRIND_N_GEN = 20

# ---------- Utilitários ----------
def checar_dependencias():
    print("=" * 62)
    print("VERIFICAÇÃO DE DEPENDÊNCIAS")
    print("=" * 62)

    ferramentas = {
        'gcc':         'compilador (obrigatório)',
        'make':        'build (obrigatório)',
        'gprof':       'perfil de tempo (pacote binutils)',
        'valgrind':    'análise de cache (contém cachegrind)',
        'cg_annotate': 'leitor do cachegrind (vem com valgrind)',
        'wget':        'baixa gprof-helper.c',
    }

    faltando = []
    for ferramenta, desc in ferramentas.items():
        ok = shutil.which(ferramenta) is not None
        print(f"  [{'✓' if ok else '✗'}] {ferramenta:<12} {desc}")
        if not ok:
            faltando.append(ferramenta)

    try:
        import matplotlib
        print(f"  [✓] matplotlib   {matplotlib.__version__}")
    except ImportError:
        print(f"  [✗] matplotlib   (pip install matplotlib)")
        faltando.append('matplotlib')

    if faltando:
        print("\n[!] Faltam: " + ", ".join(faltando))
        if 'matplotlib' in faltando:
            print("      pip install -r requirements.txt")
        if any(f in faltando for f in ('gprof', 'gcc', 'make')):
            print("      sudo apt install build-essential binutils")
        if any(f in faltando for f in ('valgrind', 'cg_annotate')):
            print("      sudo apt install valgrind")
        if 'wget' in faltando:
            print("      sudo apt install wget")
        print("    (Modos que dependem de ferramentas ausentes serão pulados.)")
    else:
        print("\n[+] Todas as dependências OK.")
    print()
    return len(faltando) == 0


def compilar(diretorio, extra_cflags=None):
    subprocess.run(['make', 'clean'], cwd=diretorio, capture_output=True)
    cmd = ['make']
    if extra_cflags:
        cmd.append(f'CFLAGS={extra_cflags}')
    r = subprocess.run(cmd, cwd=diretorio, capture_output=True, text=True)
    if r.returncode != 0:
        print(f"[erro] Falha ao compilar {diretorio}:\n{r.stderr}")
        sys.exit(1)


def ler_parametros_entrada(caminho):
    with open(caminho) as f:
        linhas = f.readlines()
    n_gen = int(linhas[0].strip())
    l, c = map(int, linhas[1].split())
    return n_gen, l, c


def preparar_entrada(nome, base=None, n_gen=None):
    """
    Copia input/<nome> para input/entrada.txt.
    Se base=None: aplica em BASE_LINEAR e BASE_PARALELO.
    Se n_gen for fornecido, substitui a primeira linha (N_GEN).
    """
    bases = [BASE_LINEAR, BASE_PARALELO] if base is None else [base]
    for b in bases:
        src = os.path.join(b, 'input', nome)
        dst = os.path.join(b, 'input', 'entrada.txt')
        if not os.path.exists(src):
            print(f"[erro] Não encontrado: {src}")
            sys.exit(1)
        if n_gen is None:
            shutil.copy(src, dst)
        else:
            with open(src) as f:
                linhas = f.readlines()
            linhas[0] = f"{n_gen}\n"
            with open(dst, 'w') as f:
                f.writelines(linhas)


def executar(cmd, cwd, env_extra=None):
    env = os.environ.copy()
    if env_extra:
        env.update(env_extra)
    return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, env=env)


def extrair_tempo(stdout):
    m = re.search(TIME_REGEX, stdout)
    return float(m.group(1).replace(',', '.')) if m else None


def garantir_dir(caminho):
    os.makedirs(caminho, exist_ok=True)


# ---------- Benchmark ----------
def medir_linear():
    tempos = []
    for _ in range(REPETICOES):
        r = executar(['./jogo_da_vida_linear'], cwd=BASE_LINEAR)
        t = extrair_tempo(r.stdout)
        if t is not None:
            tempos.append(t)
    return min(tempos) if tempos else None


def medir_paralelo(n):
    tempos = []
    for _ in range(REPETICOES):
        r = executar(['./jogo_da_vida_paralelo', str(n)], cwd=BASE_PARALELO)
        t = extrair_tempo(r.stdout)
        if t is not None:
            tempos.append(t)
    return min(tempos) if tempos else None


def rodar_benchmarks():
    print("=" * 62)
    print("BENCHMARKS: tempo, speedup e eficiência")
    print("=" * 62)
    compilar(BASE_LINEAR)
    compilar(BASE_PARALELO)

    dados = {}
    for entrada in ENTRADAS:
        print(f"\n--- {entrada} ---")
        preparar_entrada(entrada)

        t_lin = medir_linear()
        if t_lin is None:
            print("  [erro] tempo linear não detectado")
            continue
        print(f"  Linear:          {t_lin:.6f} s")

        dados[entrada] = {'linear': t_lin, 'paralelo': {}}
        for n in THREADS:
            t_par = medir_paralelo(n)
            if t_par is None:
                print(f"  Paralelo t={n}: [erro]")
                continue
            speedup = t_lin / t_par
            ef = speedup / n
            dados[entrada]['paralelo'][n] = t_par
            print(f"  Paralelo t={n:<2}:   {t_par:.6f} s | "
                  f"Speedup = {speedup:6.2f}x | Efic. = {ef*100:5.1f}%")

    with open('resultados_benchmark.json', 'w') as f:
        json.dump(dados, f, indent=2)
    print("\n[+] Dados salvos em resultados_benchmark.json")
    return dados


# ---------- Verificação de corretude ----------
def rodar_check():
    print("=" * 62)
    print("VERIFICAÇÃO: linear vs paralelo")
    print("=" * 62)
    compilar(BASE_LINEAR)
    compilar(BASE_PARALELO)

    ok_total = True
    for entrada in ENTRADAS:
        preparar_entrada(entrada)

        executar(['./jogo_da_vida_linear'], cwd=BASE_LINEAR)
        with open(os.path.join(BASE_LINEAR, 'output', 'saida.txt')) as f:
            ref = f.read()

        for n in THREADS:
            executar(['./jogo_da_vida_paralelo', str(n)], cwd=BASE_PARALELO)
            with open(os.path.join(BASE_PARALELO, 'output', 'saida.txt')) as f:
                got = f.read()
            ok = (ref == got)
            ok_total = ok_total and ok
            print(f"  {entrada} t={n:<2}: {'OK' if ok else 'FALHOU'}")

    print("\n[+] Todas as combinações OK" if ok_total
          else "\n[!] Divergências encontradas — revisar sincronização")


# ---------- gprof ----------
def garantir_gprof_helper():
    helper_so = os.path.join(BASE_PARALELO, 'gprof-helper.so')
    helper_c  = os.path.join(BASE_PARALELO, 'gprof-helper.c')
    if os.path.exists(helper_so):
        return helper_so
    if not os.path.exists(helper_c):
        url = ('https://raw.githubusercontent.com/ceph/ceph/master/'
               'src/test/gprof-helper.c')
        print("[gprof] Baixando gprof-helper.c...")
        r = subprocess.run(['wget', '-q', url, '-O', helper_c],
                           capture_output=True, text=True)
        if r.returncode != 0:
            print(f"[gprof] Falha no download: {r.stderr}")
            return None
    print("[gprof] Compilando gprof-helper.so...")
    r = subprocess.run(
        ['gcc', '-shared', '-fPIC', helper_c, '-o', helper_so,
         '-lpthread', '-ldl'],
        capture_output=True, text=True)
    if r.returncode != 0:
        print(f"[gprof] Falha na compilação: {r.stderr}")
        return None
    return helper_so


def rodar_gprof():
    """Itera sobre TODAS as entradas × TODAS as threads."""
    print("\n" + "=" * 62)
    print("GPROF — todas as entradas × todas as threads")
    print(f"        (GPROF_SCALE_GEN={GPROF_SCALE_GEN})")
    print("=" * 62)

    helper = garantir_gprof_helper()
    if helper is None:
        print("[gprof] Pulando (helper indisponível)")
        return

    dir_out = os.path.join(PERFIS_DIR, 'gprof')
    garantir_dir(dir_out)

    print("[gprof] Recompilando com -pg -O0 ...")
    compilar(BASE_PARALELO, extra_cflags='-g -pg -O0')

    total = len(ENTRADAS) * len(THREADS)
    feito = 0
    t0 = time.time()

    for entrada in ENTRADAS:
        n_gen_orig, l, c = ler_parametros_entrada(
            os.path.join(BASE_PARALELO, 'input', entrada))
        n_gen = n_gen_orig * GPROF_SCALE_GEN
        preparar_entrada(entrada, base=BASE_PARALELO, n_gen=n_gen)
        nome_base = entrada.replace('.txt', '')

        for n in THREADS:
            feito += 1
            print(f"[gprof {feito:2}/{total}] {nome_base} t={n:<2} "
                  f"L={l} C={c} N_GEN={n_gen} ...", end=' ', flush=True)

            gmon = os.path.join(BASE_PARALELO, 'gmon.out')
            if os.path.exists(gmon):
                os.remove(gmon)

            r = executar(['./jogo_da_vida_paralelo', str(n)],
                         cwd=BASE_PARALELO,
                         env_extra={'LD_PRELOAD': os.path.abspath(helper)})
            if r.returncode != 0 or not os.path.exists(gmon):
                print(f"[erro] {r.stderr.strip()[:120]}")
                continue

            out = os.path.join(dir_out, f'{nome_base}_t{n}.txt')
            with open(out, 'w') as f:
                subprocess.run(
                    ['gprof', './jogo_da_vida_paralelo', 'gmon.out'],
                    cwd=BASE_PARALELO, stdout=f, stderr=subprocess.DEVNULL)
            print("OK")

    compilar(BASE_PARALELO)   # restaura build normal
    print(f"\n[+] {total} relatórios gprof em {dir_out}/ "
          f"({time.time()-t0:.1f}s)")

# ---------- Cachegrind ----------
import csv

def extrair_metricas_cache(dir_out):
    linhas_csv = []
    for entrada in ENTRADAS:
        nome_base = entrada.replace('.txt', '')
        for n in THREADS:
            arq = os.path.join(dir_out, f'{nome_base}_t{n}_resumo.txt')
            if not os.path.exists(arq):
                continue
            with open(arq) as f:
                txt = f.read()

            m = re.search(
                r'-- Summary\n-+\n([^\n]+)\n\n([^\n]+PROGRAM TOTALS)', txt
            )
            if not m:
                continue

            cols = m.group(1).replace('_', ' ').split()
            vals = [
                int(x.replace(',', ''))
                for x in re.findall(r'([\d,]+)\s+\([\d.]+%\)', m.group(2))
            ]
            d = dict(zip(cols, vals))
            if 'Dr' not in d:
                print(f"[aviso] {arq} não possui métricas de cache (rode com --cache-sim=yes)")
                return

            acessos_d = d['Dr'] + d['Dw']
            miss_l1d  = d['D1mr'] + d['D1mw']
            hit_l1d   = acessos_d - miss_l1d
            miss_ll   = d['DLmr'] + d['DLmw']
            hit_ll    = miss_l1d - miss_ll

            linhas_csv.append({
                'entrada': nome_base,
                'threads': n,
                'Dr': d['Dr'],
                'Dw': d['Dw'],
                'acessos_L1D': acessos_d,
                'hit_L1D': hit_l1d,
                'miss_L1D': miss_l1d,
                'hit_L1D_pct': round(100 * hit_l1d / acessos_d, 4),
                'miss_L1D_pct': round(100 * miss_l1d / acessos_d, 4),
                'hit_LL_dados': hit_ll,
                'miss_LL_dados': miss_ll,
                'miss_LL_global_pct': round(100 * miss_ll / acessos_d, 4),
                'miss_LL_local_pct': round(100 * miss_ll / miss_l1d, 4) if miss_l1d else 0.0,
            })

    if linhas_csv:
        csv_path = os.path.join(dir_out, 'metricas_cache_hits_misses.csv')
        with open(csv_path, 'w', newline='') as f:
            writer = csv.DictWriter(f, fieldnames=linhas_csv[0].keys())
            writer.writeheader()
            writer.writerows(linhas_csv)
        print(f"[+] Tabela de hits/misses salva em {csv_path}")

def rodar_cachegrind():
    """Itera sobre TODAS as entradas × TODAS as threads."""
    print("\n" + "=" * 62)
    print("CACHEGRIND — todas as entradas × todas as threads")
    print(f"             (N_GEN reduzido para {CACHEGRIND_N_GEN})")
    print("=" * 62)

    if shutil.which('valgrind') is None:
        print("[cachegrind] valgrind não encontrado; pulando")
        return

    dir_out = os.path.join(PERFIS_DIR, 'cachegrind')
    garantir_dir(dir_out)

    compilar(BASE_PARALELO)

    total = len(ENTRADAS) * len(THREADS)
    feito = 0
    t0 = time.time()

    for entrada in ENTRADAS:
        _, l, c = ler_parametros_entrada(
            os.path.join(BASE_PARALELO, 'input', entrada))
        preparar_entrada(entrada, base=BASE_PARALELO,
                         n_gen=CACHEGRIND_N_GEN)
        nome_base = entrada.replace('.txt', '')

        for n in THREADS:
            feito += 1
            print(f"[cachegrind {feito:2}/{total}] {nome_base} t={n:<2} "
                  f"L={l} C={c} N_GEN={CACHEGRIND_N_GEN} ...",
                  end=' ', flush=True)

            cg = os.path.join(BASE_PARALELO, 'cachegrind.out')
            if os.path.exists(cg):
                os.remove(cg)

            r = executar(
                ['valgrind', '--tool=cachegrind', '--cache-sim=yes',
                 '--cachegrind-out-file=cachegrind.out',
                 './jogo_da_vida_paralelo', str(n)],
                cwd=BASE_PARALELO)
            if r.returncode != 0:
                print(f"[erro] {r.stderr.strip()[:120]}")
                continue

            out1 = os.path.join(dir_out, f'{nome_base}_t{n}_resumo.txt')
            with open(out1, 'w') as f:
                subprocess.run(['cg_annotate', 'cachegrind.out'],
                               cwd=BASE_PARALELO, stdout=f)

            out2 = os.path.join(dir_out, f'{nome_base}_t{n}_linha.txt')
            with open(out2, 'w') as f:
                subprocess.run(['cg_annotate', '--auto=no', 'cachegrind.out'],
                               cwd=BASE_PARALELO, stdout=f)

            if os.path.exists(cg):
                os.remove(cg)
            print("OK")
    extrair_metricas_cache(dir_out)
    print(f"\n[+] {total}×2 relatórios cachegrind em {dir_out}/ "
          f"({time.time()-t0:.1f}s)")


# ---------- Gráficos ----------
def plotar(dados):
    try:
        import matplotlib.pyplot as plt
    except ImportError:
        print("[aviso] matplotlib não instalado; pulando gráficos")
        return

    fig, axs = plt.subplots(1, 3, figsize=(18, 5))

    for entrada in ENTRADAS:
        if entrada not in dados:
            continue
        d = dados[entrada]
        ts = sorted(d['paralelo'].keys())
        if not ts:
            continue
        t_par = [d['paralelo'][t] for t in ts]
        label = entrada.replace('.txt', '')

        axs[0].plot(ts, t_par, marker='o', label=label)
        axs[0].axhline(y=d['linear'], linestyle=':', alpha=0.3)

        speedups = [d['linear'] / tp for tp in t_par]
        axs[1].plot(ts, speedups, marker='o', label=label)

        efs = [s / t for s, t in zip(speedups, ts)]
        axs[2].plot(ts, efs, marker='o', label=label)

    axs[0].set_title("Tempo de Execução vs Threads")
    axs[0].set_xlabel("Threads (Pthreads)")
    axs[0].set_ylabel("Tempo (s)")
    axs[0].legend(); axs[0].grid(True)

    axs[1].set_title("Speedup vs Threads")
    axs[1].set_xlabel("Threads (Pthreads)")
    axs[1].set_ylabel("Speedup")
    axs[1].plot(THREADS, THREADS, 'k--', label='Ideal')
    axs[1].legend(); axs[1].grid(True)

    axs[2].set_title("Eficiência vs Threads")
    axs[2].set_xlabel("Threads (Pthreads)")
    axs[2].set_ylabel("Eficiência")
    axs[2].axhline(y=1.0, color='k', linestyle='--', label='Ideal')
    axs[2].legend(); axs[2].grid(True)

    plt.tight_layout()
    plt.savefig('relatorio_desempenho.png', dpi=120)
    print("[+] Gráficos salvos em relatorio_desempenho.png")
    plt.show()


# ---------- Main ----------
def main():
    checar_dependencias()
    modo = sys.argv[1] if len(sys.argv) > 1 else '--bench'

    if modo == '--bench':
        plotar(rodar_benchmarks())
    elif modo == '--check':
        rodar_check()
    elif modo == '--gprof':
        rodar_gprof()
    elif modo == '--cachegrind':
        rodar_cachegrind()
    elif modo == '--all':
        print("\n[!] --all roda benchmark + check + gprof (16) + cachegrind (16).")
        print("    Tempo estimado: 3–10 min.\n")
        plotar(rodar_benchmarks())
        rodar_check()
        rodar_gprof()
        rodar_cachegrind()
    else:
        print(__doc__)
        sys.exit(1)


if __name__ == '__main__':
    main()