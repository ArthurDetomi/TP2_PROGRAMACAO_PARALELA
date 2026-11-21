========================================================================
TRABALHO PRÁTICO 2 - JOGO DA VIDA DE CONWAY (PTHREADS)
Aluno: Geraldo Arthur Detomi
Disciplina: Computação Paralela - Prof. Rafael Sachetto
========================================================================

PRÉ-REQUISITOS
--------------
GCC, Make e a biblioteca Pthreads (já inclusa em sistemas Linux/macOS).

COMO COMPILAR E EXECUTAR
------------------------
O projeto está dividido nas pastas "linear/" e "paralelo/".

1) VERSÃO SEQUENCIAL (LINEAR)
   $ cd linear
   $ make
   $ ./jogo_da_vida_linear

2) VERSÃO PARALELA (PTHREADS)
   $ cd paralelo
   $ make
   $ ./jogo_da_vida_paralelo <numero_de_threads>
   
   Exemplo com 4 threads:
   $ ./jogo_da_vida_paralelo 4

ARQUIVOS DE ENTRADA E SAÍDA
---------------------------
- ENTRADA: Ambos os programas leem o arquivo "input/entrada.txt".
- TESTES: A pasta "input/" já contém 4 arquivos de teste (entrada1.txt até 
  entrada4.txt) com matrizes de tamanhos diferentes.
- PARA TESTAR OUTRO ARQUIVO: Basta copiar o arquivo desejado para 
  "entrada.txt". Exemplo:
  $ cp input/entrada3.txt input/entrada.txt

- SAÍDA: O resultado da simulação (estado final do mundo) é salvo em 
  "output/saida.txt".

SOBRE OS DEMAIS ARQUIVOS
------------------------
- perfis/ e graficos/: Contêm os dados brutos coletados (gprof e 
  Cachegrind) e as imagens geradas para o relatório técnico.
- *.py (bench.py, plotar.py, cache_tabela.py): São scripts Python 
  auxiliares usados apenas para automatizar a coleta de tempos e gerar 
  os gráficos do relatório. Não fazem parte da implementação principal 
  do Jogo da Vida em C.
========================================================================