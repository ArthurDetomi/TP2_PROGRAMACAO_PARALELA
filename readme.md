# Trabalho Prático 2 - Jogo da Vida de Conway (Pthreads)

Este repositório contém a implementação sequencial e paralela do Jogo da Vida de Conway, desenvolvido para a disciplina de Computação Paralela (2026/2) do Prof. Rafael Sachetto.

O objetivo principal é demonstrar a paralelização de um autômato celular em um ambiente de memória compartilhada utilizando a biblioteca **Pthreads** (POSIX Threads), aplicando a técnica de decomposição de domínio por faixas de linhas e sincronização via barreiras.

## 📋 Pré-requisitos

Para compilar e executar os programas, você precisará de:

- Compilador C (`gcc`)
- Utilitário `make`
- Biblioteca `pthread` (geralmente já inclusa em sistemas Linux/macOS)

## 🛠️ Como Compilar e Executar

O projeto está dividido em duas pastas principais: `linear/` e `paralelo/`. Ambas possuem seus próprios `Makefiles`.

### Formato do Arquivo de Entrada

Os programas leem os parâmetros de simulação a partir do arquivo `input/entrada.txt`. O formato é:

```text
N_GEN
L C
N
X1 Y1
X2 Y2
...
XN YN
```

Onde `N_GEN` é o número de gerações, `L` e `C` são as dimensões da matriz, `N` é o número de células vivas iniciais, seguido pelas coordenadas `X Y` de cada célula.

Na pasta `input/` de ambos os diretórios, já estão disponíveis 4 arquivos de teste (`entrada1.txt`, `entrada2.txt`, `entrada3.txt`, `entrada4.txt`) com diferentes tamanhos e padrões. **Para testar, copie o arquivo desejado para `entrada.txt`** (ex: `cp input/entrada3.txt input/entrada.txt`).

---

### 1. Versão Sequencial (Linear)

```bash
# Acesse a pasta
cd linear

# Compile
make

# Execute
./jogo_da_vida_linear
```

O resultado da simulação será salvo em `output/saida.txt` e o tempo de execução será impresso no terminal.

---

### 2. Versão Paralela (Pthreads)

```bash
# Acesse a pasta
cd paralelo

# Compile
make

# Execute (passando o número de threads como argumento)
./jogo_da_vida_paralelo 4
```

_Substitua o `4` pela quantidade de threads desejada (ex: 2, 4, 8, 16)._
O resultado será salvo em `output/saida.txt` e o tempo total será impresso no terminal.

---

## 📂 Estrutura do Repositório

- **`linear/`**: Código-fonte, Makefile e arquivos de entrada/saída da versão sequencial.
- **`paralelo/`**: Código-fonte, Makefile e arquivos de entrada/saída da versão com Pthreads.
- **`perfis/`**: Contém os dados brutos de análise de desempenho coletados durante o desenvolvimento:
  - `perfis/gprof/`: Relatórios de perfilamento de tempo por função (via `gprof` + `gprof-helper` para threads).
  - `perfis/cachegrind/`: Relatórios de acertos e faltas de cache L1/LL (via `valgrind --tool=cachegrind`).
- **`graficos/`**: Gráficos gerados (tempo, speedup e eficiência) utilizados no relatório.
- **`docs/`**: Documentação e relatório técnico.

## 🐍 Scripts Python Auxiliares

Na raiz do projeto, há alguns scripts Python utilizados exclusivamente para automatizar a coleta de dados e gerar os gráficos do relatório:

- `bench.py`: Automatiza a execução das versões linear e paralela com diferentes números de threads, extraindo os tempos e gerando os gráficos de _speedup_ e eficiência.
- `plotar.py`: Lê os dados de benchmark e gera os gráficos comparativos (usando `matplotlib`).
- `cache_tabela.py`: Processa os arquivos do Cachegrind e gera a tabela de Hits/Misses de cache.

\_(O funcionamento interno destes scripts não é o foco da avaliação do trabalho, servindo apenas como ferramentas de apoio).
