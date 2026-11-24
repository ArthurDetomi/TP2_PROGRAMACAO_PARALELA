#define _XOPEN_SOURCE 700

#include "../include/matrix_util.h"
#include "../include/tempo.h"

#include <stdio.h>
#include <stdlib.h>

#include <pthread.h>

#define MORTA 0
#define VIVA 1

int N_GEN;
int L, C;
int N;

typedef struct {
  char **mundo_anterior;
  char **mundo_novo;
  pthread_barrier_t barreira;
} Simulacao;

typedef struct {
  int id;
  int inicio;
  int fim;
  Simulacao *simulacao;
} ThreadArgs;

int get_quantidade_vizinho(char **mundo, int linha, int coluna) {
  const int LIMITE = 3;

  int pos_linha = linha - 1;

  int qtd_vizinhos = 0;

  for (int i = 0; i < LIMITE; i++) {
    int pos_coluna = coluna - 1;

    if (pos_linha < 0) {
      pos_linha++;
      continue;
    }

    if (pos_linha >= L) {
      break;
    }

    for (int j = 0; j < LIMITE; j++) {
      if (pos_linha == linha && pos_coluna == coluna) {
        pos_coluna++;
        continue;
      }

      if (pos_coluna < 0 || pos_coluna >= C) {
        pos_coluna++;
        continue;
      }

      qtd_vizinhos += mundo[pos_linha][pos_coluna];

      pos_coluna++;
    }

    pos_linha++;
  }

  return qtd_vizinhos;
}

void *worker(void *arg) {
  ThreadArgs *threads_args = (ThreadArgs *)arg;
  Simulacao *simulacao = threads_args->simulacao;

  int inicio = threads_args->inicio;
  int fim = threads_args->fim;

  for (int geracao = 0; geracao < N_GEN; geracao++) {

    for (int i = inicio; i < fim; i++) {
      for (int j = 0; j < C; j++) {
        int quantidade_vizinhos =
            get_quantidade_vizinho(simulacao->mundo_anterior, i, j);

        int celula = simulacao->mundo_anterior[i][j];

        int proximo_estado = celula;

        // Se a celula é 0 ela ta morta
        if (celula == MORTA) {
          // Se uma célula morta possui exatamente três vizinhas vivas, ela vira
          // uma célula viva;
          if (quantidade_vizinhos == 3) {
            proximo_estado = VIVA;
          }
        } else {
          /*
          se a celula ta viva faça:
          Se uma célula viva possui menos que duas vizinhas vivas, ela morre;
      Se uma célula viva possui mais que três vizinhas vivas,
          ela morre.*/

          if (quantidade_vizinhos < 2 || quantidade_vizinhos > 3) {
            proximo_estado = MORTA;
          }
        }

        simulacao->mundo_novo[i][j] = proximo_estado;
      }
    }

    pthread_barrier_wait(&simulacao->barreira);

    if (threads_args->id == 0) {
      char **temp = simulacao->mundo_anterior;
      simulacao->mundo_anterior = simulacao->mundo_novo;
      simulacao->mundo_novo = temp;
    }

    pthread_barrier_wait(&simulacao->barreira);
  }

  return NULL;
}

char **aplicar_jogo_da_vida(char **mundo, int n_threads) {

  pthread_t threads[n_threads];

  ThreadArgs threads_args[n_threads];

  const int TAM_POR_THREAD = L / n_threads;

  int resto = L % n_threads;

  int sizes[n_threads];

  for (int i = 0; i < n_threads; i++) {
    sizes[i] = TAM_POR_THREAD;
  }

  if (resto > 0) {
    for (int i = 0; i < resto; i++) {
      sizes[i] += 1;
    }
  }

  Simulacao simulacao;

  simulacao.mundo_anterior = mundo;
  simulacao.mundo_novo = criar_matriz(L, C);

  pthread_barrier_init(&simulacao.barreira, NULL, n_threads);

  threads_args[0].id = 0;
  threads_args[0].inicio = 0;
  threads_args[0].fim = sizes[0];
  threads_args[0].simulacao = &simulacao;

  for (int i = 1; i < n_threads; i++) {
    threads_args[i].id = i;
    threads_args[i].inicio = threads_args[i - 1].fim;
    threads_args[i].fim = threads_args[i].inicio + sizes[i];
    threads_args[i].simulacao = &simulacao;
  }

  for (int i = 0; i < n_threads; i++) {
    pthread_create(&threads[i], NULL, worker, &threads_args[i]);
  }

  for (int i = 0; i < n_threads; i++) {
    pthread_join(threads[i], NULL);
  }

  liberar_matriz(simulacao.mundo_novo, L);
  pthread_barrier_destroy(&simulacao.barreira);

  return simulacao.mundo_anterior;
}

int main(int argc, char *argv[]) {
  if (argc != 3) {
    printf("Faltou passar a quantidade [N] de threads e o arquivo de entrada!\n");
    return 1;
  }

  int n_threads = atoi(argv[1]);

  if (n_threads <= 0) {
    printf("A quantidade de threads deve ser positiva!\n");
    return 1;
  }


  FILE *entrada_fp = fopen(argv[2], "r");

  fscanf(entrada_fp, "%d", &N_GEN);
  fscanf(entrada_fp, "%d", &L);
  fscanf(entrada_fp, "%d", &C);
  fscanf(entrada_fp, "%d", &N);

  char **mundo = criar_matriz(L, C);

  for (int i = 0; i < N; i++) {
    int l_aux, c_aux;

    fscanf(entrada_fp, "%d", &l_aux);
    fscanf(entrada_fp, "%d", &c_aux);

    mundo[l_aux][c_aux] = VIVA;
  }

  fclose(entrada_fp);
  entrada_fp = NULL;

  Temporizador tempo_total;
  iniciarTemporizador(&tempo_total);

  char **mundo_final = aplicar_jogo_da_vida(mundo, n_threads);

  finalizarTemporizador(&tempo_total);
  printf("Tempo total de execução:\n");
  imprimirTempos(&tempo_total);

  FILE *saida_fp = fopen("output/saida.txt", "w");

  for (int i = 0; i < L; i++) {
    for (int j = 0; j < C; j++) {
      fprintf(saida_fp, "%d ", mundo_final[i][j]);
    }

    fprintf(saida_fp, "\n");
  }

  liberar_matriz(mundo_final, L);

  fclose(saida_fp);
  saida_fp = NULL;

  return 0;
}