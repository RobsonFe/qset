# Desafios

Quinze exercícios, do mais simples ao mais elaborado. Você escreve em `lab/`; um teste diz se acertou.

## Preparação

Copie os testes para o app, uma única vez:

```bash
cp docs/codigo/test_desafios.py lab/test_desafios.py
```

No PowerShell: `Copy-Item docs/codigo/test_desafios.py lab/test_desafios.py`.

Rode um desafio por vez, trocando o nome da classe:

```bash
poetry run python manage.py test lab.test_desafios.NPlusOneTests
```

No começo todos falham. Os testes só conhecem URLs, JSON e models: os nomes das suas classes e métodos são livres, mas **as chaves do JSON e os parâmetros da URL precisam ser os do enunciado**.

Seus testes de base (`manage.py test lab.tests`) devem continuar passando o tempo todo.

| # | Desafio | Classe de teste |
|---|---|---|
| 1 | [Elimine o N+1](#1-elimine-o-n1) | `NPlusOneTests` |
| 2 | [Filtros simples](#2-filtros-simples) | `SimpleFilterTests` |
| 3 | [Filtros por relacionamento](#3-filtros-por-relacionamento) | `RelatedFilterTests` |
| 4 | [Serializers de leitura e de escrita](#4-serializers-de-leitura-e-de-escrita) | `ReadWriteSerializerTests` |
| 5 | [Erros do banco viram respostas HTTP](#5-erros-do-banco-viram-respostas-http) | `ErrorHandlingTests` |
| 6 | [Reposição de estoque](#6-reposição-de-estoque) | `RestockTests` |
| 7 | [Pedido com itens aninhados](#7-pedido-com-itens-aninhados) | `NestedOrderTests` |
| 8 | [Nota média em dia](#8-nota-média-em-dia) | `RatingCacheTests` |
| 9 | [Árvore de gêneros](#9-árvore-de-gêneros) | `GenreTreeTests` |
| 10 | [Álbum completo](#10-álbum-completo) | `AlbumFullTests` |
| 11 | [Estatísticas de álbuns](#11-estatísticas-de-álbuns) | `AlbumStatsTests` |
| 12 | [Ranking por formato](#12-ranking-por-formato) | `RankingTests` |
| 13 | [Faixas mais tocadas por álbum](#13-faixas-mais-tocadas-por-álbum) | `TopTracksTests` |
| 14 | [Gastos por cliente](#14-gastos-por-cliente) | `SpendingTests` |
| 15 | [Resumo mensal](#15-resumo-mensal) | `MonthlySummaryTests` |

## 1. Elimine o N+1

Faça todas as listagens usarem um número de queries que não dependa de `page_size`.

Nenhuma mudança no JSON.

**Dicas**

- Só dois recursos falham. O teste diz quais.
- Que campos do serializer percorrem relações "para muitos"?

**Leia:** [Relacionamentos e N+1](orm/03-relacionamentos.md)

```bash
poetry run python manage.py test lab.test_desafios.NPlusOneTests
```

<details>
<summary>Ver a solução</summary>

[`with_relations`](orm/08-managers.md#albumquerysetwith_relations) e [`Prefetch` das playlists](orm/03-relacionamentos.md#no-gabarito)

</details>

## 2. Filtros simples

Acrescente filtros, busca e ordenação a álbuns e pedidos.

**`/api/albums/`**: `format`, `price_min`, `price_max`, `year_min`, `year_max`, `rating_min`, `in_stock` (booleano), `tag` (slug), `search` (título e nome do artista) e `ordering`.

**`/api/orders/`**: `status` (repetível), `has_coupon` (booleano), `created_after` e `created_before` (datas, inclusive).

**Dicas**

- `filterset_fields` não basta: os parâmetros têm nomes próprios.
- Para o último dia do intervalo entrar inteiro, compare só a data.

**Leia:** [Visão geral dos filtros](filtros/README.md) e [django-filter](filtros/01-django-filter.md)

```bash
poetry run python manage.py test lab.test_desafios.SimpleFilterTests
```

<details>
<summary>Ver a solução</summary>

[Álbuns](filtros/03-referencia.md#álbuns) e [Pedidos](filtros/03-referencia.md#pedidos)

</details>

## 3. Filtros por relacionamento

Filtre pela existência de registros relacionados e pela árvore de gêneros, sem repetir linhas.

**`/api/artists/`**: `has_label`, `has_profile`, `has_albums`.

**`/api/albums/`**: `has_reviews` e `genre` (slug, incluindo todos os subgêneros).

**`/api/customers/`**: `has_orders`.

**`/api/reviews/`**: `has_comment`, em que `NULL` e texto vazio contam como sem comentário.

Todos os `has_*` aceitam `true` e `false`.

**Dicas**

- `Exists` evita o `JOIN` que duplica linhas.
- A árvore tem três níveis: `parent__parent__slug`.

**Leia:** [Exists](orm/05-subquery-e-exists.md#exists) e [Filtros com `method`](filtros/01-django-filter.md#filtros-com-method)

```bash
poetry run python manage.py test lab.test_desafios.RelatedFilterTests
```

<details>
<summary>Ver a solução</summary>

[Referência dos filtros](filtros/03-referencia.md)

</details>

## 4. Serializers de leitura e de escrita

Devolva objetos aninhados ao ler e aceite IDs ao gravar.

**`GET /api/albums/{id}/`**: `artist` e `label` como objetos com `name`; `genres` como lista de objetos com `slug`; `in_stock` booleano.

**`GET /api/artists/{id}/`**: `label` e `profile` aninhados, ou `null`.

**`POST /api/albums/`**: recebe IDs, responde 201 com o álbum aninhado.

**Dicas**

- Escolha a classe em `get_serializer_class()`, conforme `self.action`.
- A resposta do `create` padrão usa o serializer de escrita.
- Rode o desafio 1 de novo: aninhar pode trazer o N+1 de volta.

**Leia:** [Serializers](drf/01-serializers.md#leitura-e-escrita-separadas)

```bash
poetry run python manage.py test lab.test_desafios.ReadWriteSerializerTests
```

<details>
<summary>Ver a solução</summary>

[`ReadWriteViewSet`](drf/02-viewsets.md#readwriteviewset)

</details>

## 5. Erros do banco viram respostas HTTP

Troque os erros 500 por respostas que o cliente entenda.

| Situação | Status |
|---|---|
| `PATCH` de álbum com preço negativo | 400 |
| Excluir cliente com pedidos, ou gênero com filhos | 409 |
| Tornar um gênero filho de um descendente seu | 400 |

**Dicas**

- O DRF transforma em resposta qualquer `APIException`.
- Para o ciclo, suba pelos ancestrais do novo pai.

**Leia:** [Validação](drf/01-serializers.md#validação) e [Constraints](orm/09-escrita.md#constraints)

```bash
poetry run python manage.py test lab.test_desafios.ErrorHandlingTests
```

<details>
<summary>Ver a solução</summary>

[`LabModelViewSet`](drf/02-viewsets.md#labmodelviewset-exclusão-protegida) e [ciclos na árvore](drf/01-serializers.md#validate_campo-ciclos-na-árvore)

</details>

## 6. Reposição de estoque

Crie uma ação que some ao estoque sem perder atualizações simultâneas.

**`POST /api/albums/{id}/restock/`** com `{"quantity": 7}`. Responde 200 com o álbum, incluindo o `stock` novo. Quantidade menor que 1 devolve 400.

**Dicas**

- O teste não detecta a condição de corrida. Confira você mesmo que a soma ocorre no `UPDATE`.

**Leia:** [Atualizar com `F`](orm/09-escrita.md#atualizar-com-f) e [`@action`](drf/03-rotas-e-paginacao.md#action-rotas-extras)

```bash
poetry run python manage.py test lab.test_desafios.RestockTests
```

<details>
<summary>Ver a solução</summary>

[Reposição de estoque](drf/04-endpoints.md#reposição-de-estoque)

</details>

## 7. Pedido com itens aninhados

Crie o pedido e seus itens em um só request.

**`POST /api/orders/`** com `{"customer": 1, "discount": "5.00", "items": [{"album": 28, "quantity": 2}]}`.

Responde 201 com `items` (cada um com `unit_price`), `subtotal` e `total`. O preço é copiado do álbum, não enviado.

Devolve 400, sem gravar nada, para: pedido sem itens, álbum repetido ou desconto maior que o subtotal.

**Dicas**

- Serializers aninhados não gravam sozinhos: escreva `create()`.
- Uma transação garante que não sobre pedido sem itens.

**Leia:** [Transações](orm/09-escrita.md#transações) e [Validação](drf/01-serializers.md#validação)

```bash
poetry run python manage.py test lab.test_desafios.NestedOrderTests
```

<details>
<summary>Ver a solução</summary>

[`OrderWriteSerializer`](drf/01-serializers.md#orderwriteserializer-escrita-aninhada) e [`with_totals`](orm/08-managers.md#orderquerysetwith_totals)

</details>

## 8. Nota média em dia

Mantenha `Album.average_rating` correto ao criar, editar e excluir reviews pela API.

Nenhuma rota nova. Duas casas decimais; `NULL` quando o álbum fica sem reviews.

**Dicas**

- Há três métodos `perform_*`.
- E se a review mudar de álbum? O teste não cobre esse caso, mas a sua solução deveria.

**Leia:** [Subquery](orm/05-subquery-e-exists.md#uma-métrica-por-subquery) e [Transações](orm/09-escrita.md#transações)

```bash
poetry run python manage.py test lab.test_desafios.RatingCacheTests
```

<details>
<summary>Ver a solução</summary>

[`ReviewViewSet`](drf/02-viewsets.md#perform_create-perform_update-e-perform_destroy)

</details>

## 9. Árvore de gêneros

Devolva a hierarquia completa com **uma** query.

**`GET /api/genres/tree/`**: lista das raízes; cada nó tem `slug` e `children`. Sem paginação.

**Dicas**

- Busque tudo e monte em Python.
- Um dicionário por `id` resolve em uma passada.

**Leia:** [Auto-relacionamento](orm/03-relacionamentos.md#auto-relacionamento)

```bash
poetry run python manage.py test lab.test_desafios.GenreTreeTests
```

<details>
<summary>Ver a solução</summary>

[Árvore de gêneros](drf/04-endpoints.md#árvore-de-gêneros)

</details>

## 10. Álbum completo

Devolva o álbum com faixas e reviews em exatamente 5 queries.

**`GET /api/albums/{id}/full/`**: os campos do álbum, mais `tracks` (ordenadas, com `track_number`) e `reviews` (com `customer` sendo o **nome**).

**Dicas**

- As 5: álbum, gêneros, tags, faixas e reviews.
- O nome do cliente não pode custar uma query por review.

**Leia:** [`Prefetch`](orm/03-relacionamentos.md#prefetch-controlar-a-segunda-query)

```bash
poetry run python manage.py test lab.test_desafios.AlbumFullTests
```

<details>
<summary>Ver a solução</summary>

[Álbum completo](drf/04-endpoints.md#álbum-completo)

</details>

## 11. Estatísticas de álbuns

Calcule métricas por álbum e um resumo do conjunto filtrado.

**`GET /api/albums/stats/`**, paginado e em ordem decrescente de receita. Cada linha: `id`, `units_sold`, `revenue`, `review_count`, `track_count`. Vendas contam só pedidos `paid` e `shipped`.

Ao lado de `results`, `summary` com `total_albums`, `total_units_sold` e `total_revenue` de **todas** as páginas. Aceita os filtros de álbum, como `genre`.

**Dicas**

- Se os números vierem altos demais, leia sobre somas infladas.
- Requer o filtro `genre` do desafio 3.

**Leia:** [Somas infladas](orm/04-agregacao.md#somas-infladas) e [Uma métrica por subquery](orm/05-subquery-e-exists.md#uma-métrica-por-subquery)

```bash
poetry run python manage.py test lab.test_desafios.AlbumStatsTests
```

<details>
<summary>Ver a solução</summary>

[Estatísticas de álbuns](drf/04-endpoints.md#estatísticas-de-álbuns)

</details>

## 12. Ranking por formato

Classifique os álbuns por unidades vendidas dentro de cada formato.

**`GET /api/albums/ranking/`**, paginado. Cada linha: `id`, `format`, `units_sold`, `rank`. Empates dividem a posição e a seguinte é pulada.

`?top=2` mantém as posições 1 e 2. Um valor inválido devolve 400.

**Dicas**

- `Rank`, `DenseRank` ou `RowNumber`?

**Leia:** [Window functions](orm/07-window.md)

```bash
poetry run python manage.py test lab.test_desafios.RankingTests
```

<details>
<summary>Ver a solução</summary>

[Ranking por formato](orm/07-window.md#ranking-por-formato)

</details>

## 13. Faixas mais tocadas por álbum

Devolva as N faixas mais tocadas de cada álbum.

**`GET /api/tracks/top-per-album/?n=2`**, paginado, em ordem de álbum e posição. Cada linha: `id`, `album`. O padrão de `n` é 3; `n=0` devolve 400. Em caso de empate, vence a menor `track_number`.

**Dicas**

- O hífen na URL pede `url_path`.

**Leia:** [Filtrar pelo resultado da janela](orm/07-window.md#filtrar-pelo-resultado)

```bash
poetry run python manage.py test lab.test_desafios.TopTracksTests
```

<details>
<summary>Ver a solução</summary>

[Top faixas por álbum](orm/07-window.md#top-faixas-por-álbum)

</details>

## 14. Gastos por cliente

Mostre quanto cada cliente gastou e classifique-o.

**`GET /api/customers/spending/`**, paginado, do maior gasto ao menor. Cada linha: `id`, `order_count` (todos os pedidos), `total_spent`, `tier`, `has_open_order` (há pedido `pending`), `last_order_at` (ou `null`).

`total_spent` é a soma dos itens menos os descontos, só de pedidos `paid` e `shipped`. `tier`: `gold` a partir de 1500, `silver` a partir de 600, `bronze` acima de 0, `none` para 0.

**Dicas**

- O desconto é por pedido. Somado junto com os itens, conta mais de uma vez.

**Leia:** [Subquery e Exists](orm/05-subquery-e-exists.md) e [`Case` e `When`](orm/06-expressoes.md#case-e-when)

```bash
poetry run python manage.py test lab.test_desafios.SpendingTests
```

<details>
<summary>Ver a solução</summary>

[Gastos por cliente](drf/04-endpoints.md#gastos-por-cliente)

</details>

## 15. Resumo mensal

Resuma os pedidos por mês em uma query.

**`GET /api/orders/monthly-summary/`**: uma **lista**, sem paginação, do mês mais antigo ao mais recente. Cada linha: `month` (`"2026-01"`), `orders`, `pending`, `paid`, `shipped`, `canceled` e `revenue` (com desconto, só do que foi vendido).

**Dicas**

- Um `JOIN` com os itens faria `Count` contar itens.

**Leia:** [Datas](orm/06-expressoes.md#datas) e [Agregação condicional](orm/04-agregacao.md#agregação-condicional)

```bash
poetry run python manage.py test lab.test_desafios.MonthlySummaryTests
```

<details>
<summary>Ver a solução</summary>

[Resumo mensal](drf/04-endpoints.md#resumo-mensal-de-pedidos)

</details>

## Depois dos quinze

- Baixe o estoque ao pagar um pedido e devolva-o ao cancelar.
- Crie `GET /api/artists/top/`, com os artistas que mais faturaram.
- Recomende álbuns: "quem comprou este também comprou".
- Limite a uma avaliação por compra: só avalia quem comprou.
- Escreva um teste para cada um.

## Veja também

- [Gabarito](codigo/README.md), com todas as soluções reunidas
- [Ferramentas](ferramentas.md) para depurar suas consultas

---

[← Ferramentas](ferramentas.md) · [Índice](README.md) · [Gabarito →](codigo/README.md)
