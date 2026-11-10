#include <stdio.h>

#include <stdlib.h>

#define MORTA 0
#define VIVA 1

int N_GEN;
int L, C;
int N;

void verificar_alocacao(void *p) {
  if (p == NULL) {
    fprintf(stderr, "Falha ao alocar memória!\n");
    exit(EXIT_FAILURE);
  }
}

char **criar_matriz(int l, int c) {
  char **matriz = (char **)malloc(l * sizeof(char *));

  verificar_alocacao(matriz);

  for (int i = 0; i < l; i++) {
    matriz[i] = calloc(c, sizeof(char));
    verificar_alocacao(matriz[i]);
  }

  return matriz;
}

char **copiar_matriz(int linhas, int colunas, char **matriz) {
  char **nova_matriz = criar_matriz(linhas, colunas);

  for (int i = 0; i < linhas; i++) {
    for (int j = 0; j < colunas; j++) {
      nova_matriz[i][j] = matriz[i][j];
    }
  }

  return nova_matriz;
}

void liberar_matriz(char **matriz, int linhas) {
  for (int i = 0; i < linhas; i++) {
    free(matriz[i]);
  }
  free(matriz);
}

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

void aplicar_jogo_da_vida(char **mundo) {
  for (int i = 0; i < N_GEN; i++) {
    char **mundo_anterior = copiar_matriz(L, C, mundo);

    for (int i = 0; i < L; i++) {
      for (int j = 0; j < C; j++) {
        int quantidade_vizinhos = get_quantidade_vizinho(mundo_anterior, i, j);

        int celula = mundo[i][j];

        // Se a celula é 0 ela ta morta
        if (celula == MORTA) {
          // Se uma célula morta possui exatamente três vizinhas vivas, ela vira
          // uma célula viva;
          if (quantidade_vizinhos == 3) {
            mundo[i][j] = VIVA;
          }
        } else {
          /*
          se a celula ta viva faça:
          Se uma célula viva possui menos que duas vizinhas vivas, ela morre;
      Se uma célula viva possui mais que três vizinhas vivas,
          ela morre.*/

          if (quantidade_vizinhos < 2 || quantidade_vizinhos > 3) {
            mundo[i][j] = MORTA;
          }
        }
      }
    }

    liberar_matriz(mundo_anterior, L);
  }
}

int main() {
  FILE *entrada_fp = fopen("input/entrada.txt", "r");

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

  aplicar_jogo_da_vida(mundo);

  FILE *saida_fp = fopen("output/saida.txt", "w");

  for (int i = 0; i < L; i++) {
    for (int j = 0; j < C; j++) {
      fprintf(saida_fp, "%d ", mundo[i][j]);
    }

    fprintf(saida_fp, "\n");
  }

  liberar_matriz(mundo, L);

  fclose(saida_fp);
  saida_fp = NULL;

  return 0;
}