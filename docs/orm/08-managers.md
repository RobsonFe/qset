# Managers e QuerySets próprios

Annotations longas tendem a se repetir em views, comandos e testes. Um QuerySet próprio dá nome a elas: `Album.objects.with_stats()`.

> Os models do laboratório vêm **sem** estes managers, para você escrevê-los. Os exemplos desta página funcionam depois de [ativar o gabarito](#ativar-no-projeto) ou a sua versão.

## Como funciona

```python
class AlbumQuerySet(models.QuerySet):
    def in_stock(self):
        return self.filter(stock__gt=0)


class Album(models.Model):
    ...
    objects = AlbumQuerySet.as_manager()
```

- Cada método devolve um QuerySet, então é encadeável: `Album.objects.filter(year=2016).in_stock()`.
- `as_manager()` cria o manager com os mesmos métodos.
- Métodos assim **não geram migração**.

Com um `Manager` comum, `Album.objects.in_stock()` funcionaria, mas `Album.objects.filter(...).in_stock()` não.

## Ativar no projeto

1. Copie [`docs/codigo/querysets.py`](../codigo/querysets.py) para `lab/querysets.py`.
2. Em `lab/models.py`, importe as classes:

   ```python noexec
   from .querysets import (
       AlbumQuerySet,
       ArtistQuerySet,
       CustomerQuerySet,
       GenreQuerySet,
       OrderQuerySet,
   )
   ```

3. Acrescente uma linha a cada um dos cinco models, antes de `class Meta`:

   | Model | Linha |
   |---|---|
   | `Genre` | `objects = GenreQuerySet.as_manager()` |
   | `Artist` | `objects = ArtistQuerySet.as_manager()` |
   | `Album` | `objects = AlbumQuerySet.as_manager()` |
   | `Customer` | `objects = CustomerQuerySet.as_manager()` |
   | `Order` | `objects = OrderQuerySet.as_manager()` |

`models.py` importa `querysets.py`, que precisa dos models. Para evitar a importação circular, cada método importa os models **dentro** da função.

## As peças em comum

```python
# Status que contam como venda efetivada (valores de Order.Status).
SOLD_STATUSES = ("paid", "shipped")
```

<sub>[`querysets.py`, linhas 26-27](../codigo/querysets.py#L26-L27)</sub>

```python
MONEY = DecimalField(max_digits=12, decimal_places=2)
```

<sub>[`querysets.py`, linha 29](../codigo/querysets.py#L29-L29)</sub>

- **`SOLD_STATUSES`** define o que é uma venda efetivada em um único lugar.
- **`MONEY`** é o tipo das contas com dinheiro; há um equivalente, `RATING`, para notas.
- **`group_subquery`** agrega uma relação em uma subconsulta. A explicação linha a linha está em [Subquery e Exists](05-subquery-e-exists.md#group_subquery-a-versão-reutilizável).

## `AlbumQuerySet.with_relations`

```python
def with_relations(self):
    return self.select_related("artist", "label").prefetch_related("genres", "tags")
```

<sub>[`querysets.py`, linhas 45-46](../codigo/querysets.py#L45-L46)</sub>

**Retorno:** álbuns com tudo o que a listagem exibe, em 3 queries. Veja [Relacionamentos e N+1](03-relacionamentos.md#como-escolher).

## `AlbumQuerySet.with_stats`

```python
def with_stats(self):
    from .models import OrderItem, Review, Track

    reviews = Review.objects.filter(album=OuterRef("pk"))
    sales = OrderItem.objects.filter(album=OuterRef("pk"), order__status__in=SOLD_STATUSES)
    tracks = Track.objects.filter(album=OuterRef("pk"))

    return self.annotate(
        review_count=group_subquery(reviews, "album", Count("pk"), IntegerField()),
        units_sold=group_subquery(sales, "album", Sum("quantity"), IntegerField()),
        revenue=group_subquery(
            sales,
            "album",
            Sum(F("quantity") * F("unit_price"), output_field=MONEY),
            MONEY,
            default=Decimal("0"),
        ),
        track_count=group_subquery(tracks, "album", Count("pk"), IntegerField()),
        total_duration=group_subquery(tracks, "album", Sum("duration_seconds"), IntegerField()),
    )
```

<sub>[`querysets.py`, linhas 48-67](../codigo/querysets.py#L48-L67)</sub>

**Retorno:** álbuns com cinco atributos a mais.

| Atributo | Conteúdo | Sem registros |
|---|---|---|
| `review_count` | Número de reviews | 0 |
| `units_sold` | Unidades em pedidos pagos ou enviados | 0 |
| `revenue` | Soma de quantidade × preço da compra | 0 |
| `track_count` | Número de faixas | 0 |
| `total_duration` | Duração em segundos | 0 |

```python
album = Album.objects.with_stats().get(title="Ashen Throne")
(album.units_sold, album.review_count, album.track_count)  # → (9, 5, 5)
```

São os números corretos, ao contrário da [versão com dois `JOIN`s](04-agregacao.md#somas-infladas). Tudo em uma query. Uma das subconsultas:

```sql
SELECT lab_album.title AS title,
       COALESCE(
                  (SELECT COUNT(U0.id) AS value
                   FROM lab_review U0
                   WHERE U0.album_id = (lab_album.id)
                   GROUP BY U0.album_id), 0) AS review_count
FROM lab_album
ORDER BY 1 ASC, lab_album.id ASC
```

Como são annotations, servem para filtrar e ordenar:

```python
list(Album.objects.with_stats().filter(units_sold__gte=6).order_by("-units_sold", "title").values_list("title", "units_sold"))
# → [('Ashen Throne', 9),
#    ('Windfall', 7),
#    ('Protocolo Ruína', 6),
#    ('Winter Liturgy', 6)]
```

## `AlbumQuerySet.refresh_average_rating`

```python
def refresh_average_rating(self):
    """Recalcula o cache `average_rating` num único UPDATE (NULL se não há reviews)."""
    from .models import Review

    reviews = Review.objects.filter(album=OuterRef("pk"))
    return self.update(
        average_rating=group_subquery(
            reviews, "album", Round(Avg("rating"), 2), RATING, default=None
        )
    )
```

<sub>[`querysets.py`, linhas 69-78](../codigo/querysets.py#L69-L78)</sub>

**Retorno:** o número de álbuns atualizados, como qualquer `update()`.

Recalcula o cache `average_rating` em um único comando. `default=None` deixa `NULL` nos álbuns sem reviews.

```python
Album.objects.filter(title="Windfall").refresh_average_rating()  # → 1
Album.objects.get(title="Windfall").average_rating  # → Decimal('3.33')
```

```sql
UPDATE lab_album
SET average_rating = (CAST(
                             (SELECT ROUND(AVG(U0.rating), 2) AS value
                              FROM lab_review U0
                              WHERE U0.album_id = (lab_album.id)
                              GROUP BY U0.album_id) AS NUMERIC))
WHERE lab_album.id = 24
```

Quem o chama é o [`ReviewViewSet`](../drf/02-viewsets.md#perform_create-perform_update-e-perform_destroy).

## `CustomerQuerySet.with_spending`

```python
def with_spending(self):
    from .models import Order, OrderItem

    orders = Order.objects.filter(customer=OuterRef("pk"))
    sold_orders = orders.filter(status__in=SOLD_STATUSES)
    sold_items = OrderItem.objects.filter(
        order__customer=OuterRef("pk"), order__status__in=SOLD_STATUSES
    )

    gross = group_subquery(
        sold_items,
        "order__customer",
        Sum(F("quantity") * F("unit_price"), output_field=MONEY),
        MONEY,
        default=Decimal("0"),
    )
    discounts = group_subquery(
        sold_orders, "customer", Sum("discount"), MONEY, default=Decimal("0")
    )

    return self.annotate(
        order_count=group_subquery(orders, "customer", Count("pk"), IntegerField()),
        total_spent=models.ExpressionWrapper(gross - discounts, output_field=MONEY),
        has_open_order=Exists(orders.filter(status="pending")),
    )
```

<sub>[`querysets.py`, linhas 82-106](../codigo/querysets.py#L82-L106)</sub>

**Retorno:** clientes com três atributos a mais.

| Atributo | Conteúdo |
|---|---|
| `order_count` | Todos os pedidos, de qualquer status |
| `total_spent` | Itens vendidos menos descontos, só de pedidos pagos ou enviados |
| `has_open_order` | `True` se houver pedido pendente |

Itens e descontos ficam em subconsultas separadas. O desconto é um valor **por pedido**; somado junto com os itens, seria contado uma vez para cada item.

```python
customer = Customer.objects.with_spending().order_by("-total_spent").first()
(customer.name, customer.order_count, round(customer.total_spent, 2), customer.has_open_order)
# → ('João Pimentel', 6, Decimal('1871.12'), True)
```

## `OrderQuerySet.with_totals`

```python
def with_totals(self):
    from .models import OrderItem

    items = OrderItem.objects.filter(order=OuterRef("pk"))
    subtotal = group_subquery(
        items,
        "order",
        Sum(F("quantity") * F("unit_price"), output_field=MONEY),
        MONEY,
        default=Decimal("0"),
    )
    return self.annotate(
        subtotal=subtotal,
        item_count=group_subquery(items, "order", Sum("quantity"), IntegerField()),
    ).annotate(total=models.ExpressionWrapper(F("subtotal") - F("discount"), output_field=MONEY))
```

<sub>[`querysets.py`, linhas 110-124](../codigo/querysets.py#L110-L124)</sub>

**Retorno:** pedidos com `subtotal`, `item_count` (unidades, não linhas) e `total`.

```python
order = Order.objects.with_totals().filter(discount__gt=0).order_by("id").first()
(round(order.subtotal, 2), order.discount, round(order.total, 2))
# → (Decimal('73.80'), Decimal('7.38'), Decimal('66.42'))
```

## `ArtistQuerySet.with_album_count`

```python
def with_album_count(self):
    from .models import Album

    albums = Album.objects.filter(artist=OuterRef("pk"))
    return self.annotate(
        album_count=group_subquery(albums, "artist", Count("pk"), IntegerField()),
    )
```

<sub>[`querysets.py`, linhas 128-134](../codigo/querysets.py#L128-L134)</sub>

**Retorno:** artistas com `album_count`. Com uma só relação, `Count("albums")` daria o mesmo resultado; a subconsulta permite combinar com outros `annotate()` sem risco.

## `GenreQuerySet.with_descendants`

Explicado em [Q e F](02-q-e-f.md#q-no-gabarito).

```python
list(Genre.objects.with_descendants("heavy-metal").values_list("slug", flat=True))
# → ['death-metal', 'heavy-metal', 'thrash-metal']
```

## Quando criar um método

- A mesma annotation ou filtro aparece em dois ou mais lugares.
- A regra tem um nome no negócio: "vendido", "em aberto".
- A consulta é difícil de ler no meio de uma view.

Evite sobrescrever `get_queryset()` do manager padrão para esconder registros: admin, shell e relações passam a omiti-los sem aviso.

## Experimente

1. Crie `Album.objects.in_stock()` e `sold_out()`.
2. Acrescente a `with_stats` a data da última venda.
3. Escreva `Track.objects.with_playlist_count()` e use-o no serializer de faixas.

## Veja também

- [Subquery e Exists](05-subquery-e-exists.md) e [Escrita e integridade](09-escrita.md)
- [Desafio 11](../desafios.md#11-estatísticas-de-álbuns)
- Oficial: [managers](https://docs.djangoproject.com/en/6.1/topics/db/managers/), [`as_manager`](https://docs.djangoproject.com/en/6.1/topics/db/managers/#creating-a-manager-with-queryset-methods)

---

[← Window functions](../orm/07-window.md) · [Índice](../README.md) · [Escrita e integridade →](../orm/09-escrita.md)
