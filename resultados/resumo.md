# Resultados dos testes comparativos

Gerado por `python benchmark.py`. Cada linha e a media de buscas de todos os nos para todos os recursos que nao estao na origem. O random walk foi repetido com 10 seeds fixas.

Mensagens = requisicoes (incluindo duplicadas no flooding) + backtracks (random walk) + saltos da resposta ate a origem.

## Topologias

| Topologia | Descricao |
| --- | --- |
| aleatoria_30 | 30 nos, 44 arestas, grau 2-3 (media 2.93) |
| anel_12 | 12 nos, 12 arestas, grau 2-2 (media 2.0) |
| arvore_15 | 15 nos, 14 arestas, grau 1-3 (media 1.87) |
| densa_20 | 20 nos, 53 arestas, grau 3-6 (media 5.3) |
| enunciado_12 | 12 nos, 19 arestas, grau 3-4 (media 3.17) |
| malha_4x4 | 16 nos, 24 arestas, grau 2-4 (media 3.0) |
| replicada_20 | 20 nos, 29 arestas, grau 2-3 (media 2.9) |

## Comparacao com TTL = 4

| Topologia | Algoritmo | Sucesso | Msgs (media) | Msgs quando acha | Nos envolvidos | Duplicadas | Msgs recurso inexistente |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| aleatoria_30 | Flooding | 87% | 34.1 | 34.1 | 23.5 | 9.1 | 36.2 |
| aleatoria_30 | Random walk | 14% | 4.1 | 5.0 | 4.8 | 0.0 | 4.0 |
| anel_12 | Flooding | 73% | 8.4 | 8.5 | 7.5 | 0.0 | 8.0 |
| anel_12 | Random walk | 36% | 4.4 | 5.0 | 4.5 | 0.0 | 4.0 |
| arvore_15 | Flooding | 70% | 10.1 | 10.8 | 9.3 | 0.0 | 9.7 |
| arvore_15 | Random walk | 29% | 5.0 | 5.0 | 4.6 | 0.0 | 4.9 |
| densa_20 | Flooding | 100% | 68.5 | 68.5 | 19.1 | 48.5 | 87.0 |
| densa_20 | Random walk | 22% | 4.2 | 4.9 | 4.7 | 0.0 | 4.0 |
| enunciado_12 | Flooding | 100% | 21.9 | 21.9 | 11.1 | 9.9 | 27.0 |
| enunciado_12 | Random walk | 36% | 4.4 | 5.0 | 4.5 | 0.0 | 4.0 |
| malha_4x4 | Flooding | 91% | 23.9 | 23.9 | 13.3 | 9.3 | 26.8 |
| malha_4x4 | Random walk | 26% | 4.3 | 5.0 | 4.6 | 0.0 | 4.0 |
| replicada_20 | Flooding | 100% | 21.4 | 21.4 | 14.2 | 4.8 | 32.6 |
| replicada_20 | Random walk | 54% | 4.4 | 4.7 | 4.1 | 0.0 | 4.0 |

## Mensagens medias por TTL

| Topologia | Algoritmo | TTL 1 | TTL 2 | TTL 3 | TTL 4 | TTL 6 | TTL 8 | TTL 12 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| aleatoria_30 | Flooding | 3.0 | 9.0 | 19.3 | 34.1 | 49.7 | 49.9 | 49.9 |
| aleatoria_30 | Random walk | 1.0 | 2.1 | 3.1 | 4.1 | 6.2 | 8.3 | 12.5 |
| anel_12 | Flooding | 2.2 | 4.4 | 6.4 | 8.4 | 11.5 | 12.0 | 12.0 |
| anel_12 | Random walk | 1.1 | 2.2 | 3.3 | 4.4 | 6.5 | 8.7 | 12.0 |
| arvore_15 | Flooding | 2.0 | 4.7 | 7.4 | 10.1 | 14.2 | 14.2 | 14.2 |
| arvore_15 | Random walk | 1.1 | 2.3 | 3.7 | 5.0 | 7.5 | 10.1 | 14.1 |
| densa_20 | Flooding | 5.6 | 29.3 | 62.7 | 68.5 | 68.5 | 68.5 | 68.5 |
| densa_20 | Random walk | 1.1 | 2.1 | 3.2 | 4.2 | 6.3 | 8.4 | 12.5 |
| enunciado_12 | Flooding | 3.5 | 10.9 | 19.8 | 21.9 | 21.9 | 21.9 | 21.9 |
| enunciado_12 | Random walk | 1.1 | 2.2 | 3.3 | 4.4 | 6.6 | 8.7 | 12.0 |
| malha_4x4 | Flooding | 3.2 | 9.8 | 17.4 | 23.9 | 27.5 | 27.6 | 27.6 |
| malha_4x4 | Random walk | 1.1 | 2.1 | 3.2 | 4.3 | 6.5 | 8.7 | 13.0 |
| replicada_20 | Flooding | 3.4 | 9.4 | 15.8 | 21.4 | 22.0 | 22.0 | 22.0 |
| replicada_20 | Random walk | 1.2 | 2.3 | 3.3 | 4.4 | 6.2 | 7.6 | 9.3 |

## Taxa de sucesso por TTL

| Topologia | Algoritmo | TTL 1 | TTL 2 | TTL 3 | TTL 4 | TTL 6 | TTL 8 | TTL 12 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| aleatoria_30 | Flooding | 10% | 30% | 59% | 87% | 100% | 100% | 100% |
| aleatoria_30 | Random walk | 3% | 7% | 10% | 14% | 20% | 27% | 41% |
| anel_12 | Flooding | 18% | 36% | 55% | 73% | 100% | 100% | 100% |
| anel_12 | Random walk | 9% | 18% | 27% | 36% | 55% | 73% | 100% |
| arvore_15 | Flooding | 13% | 31% | 50% | 70% | 100% | 100% | 100% |
| arvore_15 | Random walk | 7% | 14% | 21% | 29% | 43% | 57% | 86% |
| densa_20 | Flooding | 28% | 89% | 100% | 100% | 100% | 100% | 100% |
| densa_20 | Random walk | 6% | 11% | 17% | 22% | 33% | 43% | 64% |
| enunciado_12 | Flooding | 29% | 85% | 100% | 100% | 100% | 100% | 100% |
| enunciado_12 | Random walk | 9% | 19% | 27% | 36% | 55% | 73% | 100% |
| malha_4x4 | Flooding | 20% | 48% | 74% | 91% | 100% | 100% | 100% |
| malha_4x4 | Random walk | 7% | 13% | 20% | 26% | 39% | 53% | 79% |
| replicada_20 | Flooding | 41% | 86% | 99% | 100% | 100% | 100% | 100% |
| replicada_20 | Random walk | 17% | 30% | 42% | 54% | 71% | 84% | 97% |
