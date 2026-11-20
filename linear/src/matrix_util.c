
#include "../include/matrix_util.h"

#include <stdio.h>
#include <stdlib.h>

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