# Window functions

Uma agregação reduz o grupo a uma linha. Uma *window function* calcula sobre o grupo e **mantém todas as linhas**. Serve para posições, top N por grupo, acumulados e comparação com a linha vizinha.

## Anatomia

```python
ranked = Album.objects.annotate(
    rank=Window(
        expression=Rank(),              # o que calcular
        partition_by=[F("format")],     # recomeça a cada formato
        order_by=F("price").desc(),     # ordem dentro do grupo
    )
)
list(ranked.order_by("format", "rank").values_list("format", "rank", "title")[:4])
# → [('cd', 1, 'Crown of Rivets'),
#    ('cd', 2, 'Ashen Throne'),
#    ('cd', 3, 'Protocolo Ruína'),
#    ('cd', 4, 'Beneath the Undertow')]
```

```sql
SELECT lab_album.format AS format,
       RANK() OVER (PARTITION BY lab_album.format
                    ORDER BY lab_album.price DESC) AS rank, lab_album.title AS title
FROM lab_album
ORDER BY 1 ASC, 2 ASC
```

O `order_by` de dentro da janela define o cálculo. O de fora define a ordem do resultado. São independentes.

## `Rank`, `DenseRank` e `RowNumber`

A diferença aparece nos empates. Os álbuns digitais por número de faixas:

```python
order = F("n").desc()
rows = (
    Album.objects.filter(format="digital")
    .annotate(n=Count("tracks"))
    .annotate(
        rank=Window(Rank(), order_by=order),
        dense=Window(DenseRank(), order_by=order),
        row=Window(RowNumber(), order_by=[order, F("id").asc()]),
    )
    .order_by("row")
)
list(rows.values_list("title", "n", "rank", "dense", "row"))
# → [('Phase Garden', 7, 1, 1, 1),
#    ("The Cartographer's Dream", 6, 2, 2, 2),
#    ('Sol de Meia-Noite', 6, 2, 2, 3),
#    ('Río Nocturno', 6, 2, 2, 4),
#    ('Vector Zero', 6, 2, 2, 5),
#    ('Meridian Live', 5, 6, 3, 6),
#    ('Salt and Marrow', 5, 6, 3, 7),
#    ('Sessões Perdidas', 0, 8, 4, 8)]
```

| Função | Em caso de empate |
|---|---|
| `Rank` | Repete a posição e pula as seguintes |
| `DenseRank` | Repete a posição e não pula |
| `RowNumber` | Nunca repete; o desempate depende do `order_by` |

Para "o top 3 com empates", use `Rank`. Para "exatamente 3 linhas", use `RowNumber`, sempre com um critério de desempate.

## Filtrar pelo resultado

Funciona como em qualquer annotation:

```python
top = Track.objects.annotate(
    position=Window(RowNumber(), partition_by=[F("album_id")], order_by=[F("plays_count").desc(), F("track_number").asc()])
).filter(position=1)
top.count()  # → 29
```

```sql
SELECT title
FROM
  (SELECT *
   FROM
     (SELECT lab_track.title AS title,
             ROW_NUMBER() OVER (PARTITION BY lab_track.album_id
                                ORDER BY lab_track.plays_count DESC) AS qual0, lab_track.album_id AS qual1, lab_track.track_number AS qual2
      FROM lab_track
      ORDER BY lab_track.album_id ASC, lab_track.track_number ASC) QUALIFY
   WHERE qual0 = 1) qualify_mask
ORDER BY qual1 ASC, qual2 ASC
```

O SQL não permite window functions no `WHERE`, então o Django envolve tudo em uma subconsulta. O filtro por `position` age **depois** do cálculo.

A ordem das chamadas entre condições comuns e a annotation não importa: as que não dependem da janela vão para o `WHERE` interno e **mudam o conjunto ranqueado**.

## No gabarito

### Ranking por formato

```python
@action(detail=False)
def ranking(self, request):
    """Ranking de vendas dentro de cada formato. Use ?top=3 para cortar."""
    albums = self._filtered_albums().annotate(
        rank=Window(
            expression=Rank(),
            partition_by=[F("format")],
            order_by=F("units_sold").desc(),
        )
    )
    top = positive_int_param(request, "top", None)
    if top:
        albums = albums.filter(rank__lte=top)
    page = self.paginate_queryset(albums.order_by("format", "rank", "title"))
    data = serializers.AlbumRankingSerializer(page, many=True).data
    return self.get_paginated_response(data)
```

<sub>[`views.py`, linhas 236-251](../codigo/views.py#L236-L251)</sub>

`units_sold` é uma [subquery](08-managers.md#albumquerysetwith_stats), e a janela pode ordenar por ela.

O método parte de `_filtered_albums()`, e não do queryset filtrado direto:

```python
def _filtered_albums(self):
    """Álbuns que passam nos filtros, num queryset limpo para agregar.

    O filtro de gênero usa distinct(), que só age depois das window
    functions; filtrar por pk__in evita linhas repetidas no cálculo.
    """
    ids = self.filter_queryset(Album.objects.all()).values("pk")
    return Album.objects.filter(pk__in=ids).select_related("artist").with_stats()
```

<sub>[`views.py`, linhas 199-206](../codigo/views.py#L199-L206)</sub>

O [filtro de gênero](../filtros/03-referencia.md#álbuns) usa `distinct()`, que só age depois das window functions. Um álbum que casa por dois gêneros entraria duas vezes na contagem do ranking. Filtrar por `pk__in` garante uma linha por álbum antes do cálculo.

### Top faixas por álbum

```python
@action(detail=False, url_path="top-per-album")
def top_per_album(self, request):
    """As N faixas mais tocadas de cada álbum (?n=3), com RowNumber."""
    limit = positive_int_param(request, "n", 3)
    tracks = (
        self.filter_queryset(self.get_queryset())
        .annotate(
            position_in_album=Window(
                expression=RowNumber(),
                partition_by=[F("album_id")],
                order_by=[F("plays_count").desc(), F("track_number").asc()],
            )
        )
        .filter(position_in_album__lte=limit)
        .order_by("album_id", "position_in_album")
    )
    page = self.paginate_queryset(tracks)
    data = serializers.TopTrackSerializer(page, many=True).data
    return self.get_paginated_response(data)
```

<sub>[`views.py`, linhas 272-290](../codigo/views.py#L272-L290)</sub>

`partition_by` recomeça a numeração em cada álbum, e `track_number` desempata faixas com o mesmo número de reproduções.

## Outros usos

**Acumulado.** Uma agregação com `order_by` soma da primeira linha até a atual:

```python
tracks = Track.objects.filter(album__title="Windfall").annotate(
    starts_at=Window(Sum("duration_seconds"), order_by=F("track_number").asc()) - F("duration_seconds")
)
list(tracks.values_list("track_number", "duration_seconds", "starts_at")[:3])
# → [(1, 311, 0), (2, 211, 311), (3, 229, 522)]
```

**Linha vizinha.** `Lag` olha para trás e `Lead` para a frente:

```python
from django.db.models.functions import Lag

orders = Order.objects.annotate(
    previous=Window(Lag("created_at"), partition_by=[F("customer")], order_by=F("created_at").asc())
)
[o.previous and o.previous.date().isoformat() for o in orders.filter(customer__name="Ana Beatriz Lima").order_by("created_at")]
# → [None, '2025-06-01']
```

**Total do grupo ao lado de cada linha.** Janela sem `order_by`:

```python
albums = Album.objects.annotate(format_average=Window(Avg("price"), partition_by=[F("format")]))
albums.filter(price__gt=F("format_average")).count()  # → 14
```

## Armadilhas

- **`Rank()` sem `order_by`** dá a posição 1 a todas as linhas.
- **Uma window function não pode ficar dentro de uma agregação em `annotate`**, como `annotate(m=Max(Window(...)))`: o banco recusa. Já `annotate(r=Window(...)).aggregate(Max("r"))` funciona, porque o Django usa uma subconsulta.
- **`distinct()` depois da janela** não corrige linhas que já entraram duplicadas no cálculo.

## Experimente

1. As duas reviews mais recentes de cada álbum.
2. O faturamento mensal com o acumulado do período.
3. O intervalo médio, em dias, entre pedidos do mesmo cliente.

## Veja também

- [`Prefetch` com fatia](03-relacionamentos.md#com-fatias), que usa a mesma técnica
- [Desafio 12](../desafios.md#12-ranking-por-formato) e [desafio 13](../desafios.md#13-faixas-mais-tocadas-por-álbum)
- Oficial: [`Window`](https://docs.djangoproject.com/en/6.1/ref/models/expressions/#window-functions), [funções de janela](https://docs.djangoproject.com/en/6.1/ref/models/database-functions/#window-functions)

---

[← Expressões e funções](../orm/06-expressoes.md) · [Índice](../README.md) · [Managers e QuerySets próprios →](../orm/08-managers.md)
