# Endpoints avançados

Oito endpoints do gabarito, cada um com o request, o código, o passo a passo e a resposta. Eles **não existem** no projeto: são o assunto dos [desafios](../desafios.md). Tente antes de ler a solução.

| Endpoint | Técnica principal | Queries |
|---|---|---|
| [`GET /api/genres/tree/`](#árvore-de-gêneros) | Auto-relacionamento em Python | 1 |
| [`GET /api/albums/{id}/full/`](#álbum-completo) | `Prefetch` | 5 |
| [`GET /api/albums/stats/`](#estatísticas-de-álbuns) | `Subquery`, `aggregate` | 3 |
| [`GET /api/albums/ranking/`](#ranking-por-formato) | `Rank` | 2 |
| [`POST /api/albums/{id}/restock/`](#reposição-de-estoque) | `F` | — |
| [`GET /api/tracks/top-per-album/`](#faixas-mais-tocadas-por-álbum) | `RowNumber` | 2 |
| [`GET /api/customers/spending/`](#gastos-por-cliente) | `Case/When`, `Exists` | 2 |
| [`GET /api/orders/monthly-summary/`](#resumo-mensal-de-pedidos) | `TruncMonth`, agregação condicional | 1 |

## Árvore de gêneros

```python
@action(detail=False, pagination_class=None, filter_backends=[])
def tree(self, request):
    """Hierarquia completa com uma única query, montada em Python."""
    rows = list(Genre.objects.order_by("name", "slug").values("id", "name", "slug", "parent_id"))
    nodes = {row["id"]: {**row, "children": []} for row in rows}
    roots = []
    for row in rows:
        node = nodes[row["id"]]
        parent_id = node.pop("parent_id")
        (nodes[parent_id]["children"] if parent_id else roots).append(node)
    return Response(roots)
```

<sub>[`views.py`, linhas 128-138](../codigo/views.py#L128-L138)</sub>

**Retorno:** uma lista de raízes, cada uma com `children` aninhados. Não há serializer: `values()` já produz dicionários.

A montagem está explicada em [Auto-relacionamento](../orm/03-relacionamentos.md#auto-relacionamento).

```jsonc
[
  {
    "id": 7,
    "name": "Electronic",
    "slug": "electronic",
    "children": [
      {
        "id": 8,
        "name": "House",
        "slug": "house",
        "children": []
      },
      {
        "id": 9,
        "name": "Progressive",
        "slug": "progressive-electronic",
        "children": []
      }
    ]
  },
  {
    "id": 10,
    "name": "Jazz",
    "slug": "jazz",
    "children": [
      {
        "id": 11,
        "name": "Bebop",
        "slug": "bebop",
        "children": []
      }
    ]
  }
  // ... mais 2
]
```

[Desafio 9](../desafios.md#9-árvore-de-gêneros)

## Álbum completo

```python
@action(detail=True)
def full(self, request, pk=None):
    """Álbum com faixas e reviews: número fixo de queries (Prefetch)."""
    return Response(self.get_serializer(self.get_object()).data)
```

<sub>[`views.py`, linhas 208-211](../codigo/views.py#L208-L211)</sub>

A ação tem uma linha porque o trabalho está em outros dois lugares: [`get_queryset`](02-viewsets.md#queryset-ou-get_queryset), que acrescenta os `Prefetch`, e `get_serializer_class`, que escolhe o `AlbumFullSerializer`.

`get_object()` aplica os filtros, busca pelo `pk` e devolve 404 se não achar.

**Retorno:** o álbum com `tracks` e `reviews`. São sempre 5 queries: álbum, gêneros, tags, faixas e reviews.

```jsonc
{
  "id": 28,
  "title": "Ashen Throne",
  "artist": { "id": 14, "name": "Hollow Crown", "country": "Noruega" },
  "label": { "id": 2, "name": "Iron Anvil Music", "country": "Reino Unido" },
  "year": 2004,
  "release_date": "2004-01-30",
  "price": "57.90",
  "stock": 8,
  "in_stock": true,
  "format": "cd",
  "format_display": "CD",
  "average_rating": "4.40",
  "genres": [
    { "id": 4, "name": "Death Metal", "slug": "death-metal" },
    { "id": 2, "name": "Heavy Metal", "slug": "heavy-metal" }
  ],
  "tags": [
    { "id": 4, "name": "Conceitual", "slug": "conceitual" },
    { "id": 9, "name": "Cult", "slug": "cult" }
  ],
  "review_count": 5,
  "units_sold": 9,
  "track_count": 5,
  "tracks": [
    {
      "id": 157,
      "track_number": 1,
      "title": "Silver Echo",
      "duration_seconds": 294,
      "is_explicit": false,
      "plays_count": 887
    },
    {
      "id": 158,
      "track_number": 2,
      "title": "Iron Garden",
      "duration_seconds": 349,
      "is_explicit": false,
      "plays_count": 876
    }
    // ... mais 3
  ],
  "reviews": [
    {
      "id": 24,
      "customer": "Noah Keller",
      "rating": 4,
      "comment": "Ótima produção.",
      "created_at": "2026-08-12T14:00:00-03:00"
    },
    {
      "id": 47,
      "customer": "Felipe Rocha",
      "rating": 5,
      "comment": null,
      "created_at": "2026-07-08T14:00:00-03:00"
    }
    // ... mais 3
  ]
}
```

[Desafio 10](../desafios.md#10-álbum-completo)

## Estatísticas de álbuns

```python
@action(detail=False)
def stats(self, request):
    """Métricas por álbum (annotate) e totais do conjunto filtrado (aggregate)."""
    albums = self._filtered_albums()
    summary = albums.aggregate(
        total_albums=Count("pk"),
        out_of_stock=Count("pk", filter=Q(stock=0)),
        total_units_sold=Coalesce(Sum("units_sold"), 0),
        total_revenue=Coalesce(Sum("revenue"), Value(0), output_field=MONEY),
        average_price=Avg("price"),
        min_price=Min("price"),
        max_price=Max("price"),
    )
    for key in ("total_revenue", "average_price", "min_price", "max_price"):
        if summary[key] is not None:
            summary[key] = f"{summary[key]:.2f}"

    page = self.paginate_queryset(albums.order_by("-revenue", "pk"))
    data = serializers.AlbumStatsSerializer(page, many=True).data
    response = self.get_paginated_response(data)
    response.data["summary"] = summary
    return response
```

<sub>[`views.py`, linhas 213-234](../codigo/views.py#L213-L234)</sub>

1. **`_filtered_albums()`** aplica os filtros da URL e devolve um queryset limpo, com [`with_stats`](../orm/08-managers.md#albumquerysetwith_stats). O motivo está em [Window functions](../orm/07-window.md#ranking-por-formato).
2. **`aggregate`** calcula os totais do conjunto filtrado **inteiro**, não só da página. Ele soma annotations, então o Django usa uma subconsulta.
3. **`Coalesce(Sum(...), 0)`** evita `null` quando nenhum álbum passa no filtro.
4. **O laço** formata os decimais com duas casas.
5. **`order_by("-revenue", "pk")`** ordena por receita, com desempate.
6. **`summary`** entra na resposta paginada.

**Retorno:** a página de álbuns com métricas e, ao lado, o resumo.

```jsonc
{
  "count": 18,
  "next": "http://127.0.0.1:8000/api/albums/stats/?genre=rock&page=2&page_size=2",
  "previous": null,
  "results": [
    {
      "id": 10,
      "title": "The Cartographer's Dream",
      "artist": "The Paper Satellites",
      "format": "vinyl",
      "price": "279.00",
      "stock": 0,
      "average_rating": "3.00",
      "review_count": 1,
      "units_sold": 5,
      "revenue": "1367.10",
      "track_count": 6,
      "total_duration": 3487
    }
    // ... mais 1
  ],
  "summary": {
    "total_albums": 18,
    "out_of_stock": 3,
    "total_units_sold": 77,
    "total_revenue": "8415.85",
    "average_price": "113.03",
    "min_price": "24.90",
    "max_price": "349.90"
  }
}
```

[Desafio 11](../desafios.md#11-estatísticas-de-álbuns)

## Ranking por formato

O código e a explicação estão em [Window functions](../orm/07-window.md#ranking-por-formato).

- **`?top=1`** mantém só os líderes. Empates aparecem todos, porque o cálculo usa `Rank`.
- Os filtros agem **antes** do ranking: com `?genre=rock`, as posições são entre os álbuns de rock.

**Retorno:** álbuns ordenados por formato e posição.

```jsonc
{
  "count": 4,
  "next": null,
  "previous": null,
  "results": [
    {
      "id": 28,
      "title": "Ashen Throne",
      "artist": "Hollow Crown",
      "format": "cd",
      "units_sold": 9,
      "rank": 1
    },
    {
      "id": 8,
      "title": "Salt and Marrow",
      "artist": "Grave Tide",
      "format": "digital",
      "units_sold": 5,
      "rank": 1
    },
    {
      "id": 26,
      "title": "Vector Zero",
      "artist": "Kosmo Vector",
      "format": "digital",
      "units_sold": 5,
      "rank": 1
    },
    {
      "id": 29,
      "title": "Winter Liturgy",
      "artist": "Hollow Crown",
      "format": "vinyl",
      "units_sold": 6,
      "rank": 1
    }
  ]
}
```

Os dois primeiros digitais têm as mesmas vendas e dividem o 1º lugar.

[Desafio 12](../desafios.md#12-ranking-por-formato)

## Reposição de estoque

```python
@action(detail=True, methods=["post"])
def restock(self, request, pk=None):
    """Soma ao estoque com F(), sem condição de corrida."""
    album = self.get_object()
    serializer = self.get_serializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    Album.objects.filter(pk=album.pk).update(
        stock=F("stock") + serializer.validated_data["quantity"]
    )
    return self._read_response(album)
```

<sub>[`views.py`, linhas 253-262](../codigo/views.py#L253-L262)</sub>

```python
class RestockSerializer(serializers.Serializer):
    quantity = serializers.IntegerField(min_value=1, max_value=10_000)
```

<sub>[`serializers.py`, linhas 244-245](../codigo/serializers.py#L244-L245)</sub>

1. **`get_object()`** garante o 404 para um álbum inexistente.
2. **`RestockSerializer`** valida a quantidade. É um `Serializer` simples, sem model.
3. **`update` com `F`** soma no banco, sem [perder atualizações simultâneas](../orm/09-escrita.md#atualizar-com-f).
4. **`_read_response`** busca o álbum atualizado.

**Retorno:** o álbum no formato de leitura, com status 200.

```http
POST /api/albums/28/restock/
Content-Type: application/json

{
  "quantity": 0
}
```

Resposta `400`:

```jsonc
{
  "quantity": [ "Certifque-se de que este valor seja maior ou igual a 1." ]
}
```

[Desafio 6](../desafios.md#6-reposição-de-estoque)

## Faixas mais tocadas por álbum

O código está em [Window functions](../orm/07-window.md#top-faixas-por-álbum). Use `?n=` para mudar a quantidade; o padrão é 3.

**Retorno:** até `n` faixas por álbum, com `position_in_album`.

```jsonc
{
  "count": 29,
  "next": "http://127.0.0.1:8000/api/tracks/top-per-album/?n=1&page=2&page_size=2",
  "previous": null,
  "results": [
    {
      "id": 1,
      "album": 1,
      "album_title": "Chão de Brasa",
      "artist_name": "Cinza Vulcânica",
      "title": "Rua de Vidro",
      "track_number": 1,
      "duration_seconds": 173,
      "duration_display": "2:53",
      "is_explicit": true,
      "plays_count": 3159,
      "position_in_album": 1
    },
    {
      "id": 9,
      "album": 2,
      "album_title": "Chão de Brasa",
      "artist_name": "Cinza Vulcânica",
      "title": "Sombra sem Fim",
      "track_number": 4,
      "duration_seconds": 316,
      "duration_display": "5:16",
      "is_explicit": false,
      "plays_count": 18742,
      "position_in_album": 1
    }
  ]
}
```

[Desafio 13](../desafios.md#13-faixas-mais-tocadas-por-álbum)

## Gastos por cliente

```python
@action(detail=False)
def spending(self, request):
    """Quanto cada cliente gastou, com faixa (Case/When) e pedido em aberto."""
    last_order = Order.objects.filter(customer=OuterRef("pk")).order_by("-created_at")
    customers = (
        self.filter_queryset(Customer.objects.with_spending().order_by("-total_spent", "id"))
        .annotate(
            last_order_at=Subquery(last_order.values("created_at")[:1]),
            tier=Case(
                When(total_spent__gte=1500, then=Value("gold")),
                When(total_spent__gte=600, then=Value("silver")),
                When(total_spent__gt=0, then=Value("bronze")),
                default=Value("none"),
                output_field=CharField(),
            ),
        )
    )
    page = self.paginate_queryset(customers)
    data = serializers.CustomerSpendingSerializer(page, many=True).data
    return self.get_paginated_response(data)
```

<sub>[`views.py`, linhas 331-350](../codigo/views.py#L331-L350)</sub>

1. **`with_spending()`** calcula `order_count`, `total_spent` e `has_open_order`.
2. **`last_order`** é uma [`Subquery`](../orm/05-subquery-e-exists.md#outerref-e-subquery) com o pedido mais recente, de qualquer status.
3. **`tier`** classifica com [`Case/When`](../orm/06-expressoes.md#case-e-when). A ordem importa: a primeira condição verdadeira vence.

| Faixa | Total gasto |
|---|---|
| `gold` | 1500 ou mais |
| `silver` | 600 ou mais |
| `bronze` | Acima de 0 |
| `none` | 0 |

**Retorno:** clientes, do que mais gastou ao que menos gastou.

```jsonc
{
  "count": 20,
  "next": "http://127.0.0.1:8000/api/customers/spending/?page=2&page_size=2",
  "previous": null,
  "results": [
    {
      "id": 10,
      "name": "João Pimentel",
      "city": "Porto",
      "is_vip": false,
      "order_count": 6,
      "total_spent": "1871.12",
      "tier": "gold",
      "has_open_order": true,
      "last_order_at": "2026-10-12T15:26:00-03:00"
    },
    {
      "id": 1,
      "name": "Ana Beatriz Lima",
      "city": "São Paulo",
      "is_vip": true,
      "order_count": 2,
      "total_spent": "1673.60",
      "tier": "gold",
      "has_open_order": false,
      "last_order_at": "2026-05-03T13:02:00-03:00"
    }
  ]
}
```

[Desafio 14](../desafios.md#14-gastos-por-cliente)

## Resumo mensal de pedidos

```python
@action(detail=False, url_path="monthly-summary", pagination_class=None)
def monthly_summary(self, request):
    """Pedidos e faturamento por mês (TruncMonth + agregação condicional)."""
    ids = self.filter_queryset(Order.objects.all()).values("pk")
    sold = Q(status__in=SOLD_STATUSES)
    rows = (
        Order.objects.filter(pk__in=ids)
        .with_totals()
        .annotate(month=TruncMonth("created_at"))
        .values("month")
        .annotate(
            orders=Count("pk"),
            pending=Count("pk", filter=Q(status=Order.Status.PENDING)),
            paid=Count("pk", filter=Q(status=Order.Status.PAID)),
            shipped=Count("pk", filter=Q(status=Order.Status.SHIPPED)),
            canceled=Count("pk", filter=Q(status=Order.Status.CANCELED)),
            revenue=Coalesce(Sum("total", filter=sold), Value(0), output_field=MONEY),
        )
        .order_by("month")
    )
    return Response(
        [
            {**row, "month": row["month"].strftime("%Y-%m"), "revenue": f"{row['revenue']:.2f}"}
            for row in rows
        ]
    )
```

<sub>[`views.py`, linhas 368-393](../codigo/views.py#L368-L393)</sub>

1. **`ids`** aplica os filtros da URL, como em `_filtered_albums`.
2. **`with_totals()`** traz o `total` de cada pedido, já com desconto, sem `JOIN` com os itens. Por isso `Count("pk")` conta pedidos, e não itens.
3. **`TruncMonth`** cria o mês e **`values("month")`** agrupa por ele.
4. **`Count(..., filter=...)`** conta cada status na mesma query.
5. **`revenue`** soma só o que foi vendido; `Coalesce` cobre meses sem vendas.
6. A lista final formata mês e valor.

**Retorno:** uma lista, sem paginação, do mês mais antigo ao mais recente. Meses sem pedidos não aparecem.

```jsonc
[
  {
    "month": "2026-07",
    "orders": 3,
    "pending": 1,
    "paid": 1,
    "shipped": 0,
    "canceled": 1,
    "revenue": "57.80"
  },
  {
    "month": "2026-08",
    "orders": 4,
    "pending": 0,
    "paid": 2,
    "shipped": 2,
    "canceled": 0,
    "revenue": "1132.74"
  },
  {
    "month": "2026-09",
    "orders": 3,
    "pending": 0,
    "paid": 2,
    "shipped": 0,
    "canceled": 1,
    "revenue": "421.63"
  }
]
```

[Desafio 15](../desafios.md#15-resumo-mensal)

## Experimente

1. Compare o SQL de `/stats/` com e sem `?genre=rock`.
2. Acrescente `?format=` ao ranking e explique por que ele já funciona.
3. Crie `GET /api/artists/top/`, com os artistas que mais venderam.

## Veja também

- [Referência dos filtros](../filtros/03-referencia.md), aplicáveis a estes endpoints
- [Managers e QuerySets próprios](../orm/08-managers.md)

---

[← Rotas e paginação](../drf/03-rotas-e-paginacao.md) · [Índice](../README.md) · [Visão geral dos filtros →](../filtros/README.md)
