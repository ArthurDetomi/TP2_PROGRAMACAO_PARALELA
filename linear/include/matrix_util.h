#ifndef MATRIX_UTIL_H
#define MATRIX_UTIL_H

void verificar_alocacao(void *p);

char **criar_matriz(int l, int c);

char **copiar_matriz(int linhas, int colunas, char **matriz);

void liberar_matriz(char **matriz, int linhas);

#endif