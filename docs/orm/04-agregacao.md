# Agregação

Contar, somar e tirar médias no banco, sem trazer as linhas para o Python. E como evitar o erro que produz números errados sem avisar.

## `aggregate`: um resultado para tudo

Devolve um **dicionário** e encerra o QuerySet:

```python
Album.objects.aggregate(total=Count("id"), average=Avg("price"), cheapest=Min("price"), priciest=Max("price"))
# → {'total': 30,
#    'average': Decimal('111.540000000000'),
#    'cheapest': Decimal('9.90000000000000'),
#    'priciest': Decimal('420')}
```

Em um conjunto vazio, `Count` devolve 0, mas `Sum`, `Avg`, `Min` e `Max` devolvem `None`:

```python
Album.objects.filter(year=1800).aggregate(n=Count("id"), total=Sum("price"))
# → {'n': 0, 'total': None}
Album.objects.filter(year=1800).aggregate(total=Sum("price", default=0))
# → {'total': Decimal('0')}
```

## `annotate`: um resultado por linha

Acrescenta um atributo a cada objeto e devolve um QuerySet, que continua podendo ser filtrado e ordenado:

```python
artists = Artist.objects.annotate(album_count=Count("albums")).order_by("-album_count", "name")
[(a.name, a.album_count) for a in artists[:3]]
# → [('Cinza Vulcânica', 3), ('Iron Meridian', 3), ('Quarteto Maré Alta', 3)]
artists.filter(album_count=0).get().name  # → 'Silent Debut'
```

```sql
SELECT lab_tag.name AS name, COUNT(lab_album_tags.album_id) AS n
FROM lab_tag
LEFT OUTER JOIN lab_album_tags ON (lab_tag.id = lab_album_tags.tag_id)
GROUP BY lab_tag.id, 1, lab_tag.slug
```

O `LEFT OUTER JOIN` mantém quem não tem relacionados, com contagem 0.

### Resumo das diferenças

| | `aggregate` | `annotate` |
|---|---|---|
| Devolve | Dicionário | QuerySet |
| Quantos resultados | Um | Um por linha |
| SQL | `SELECT SUM(...)` | `SELECT ..., SUM(...) GROUP BY` |
| Encadeável | Não | Sim |

## Agregação condicional

`filter=` restringe **uma** agregação, sem afetar as outras:

```python
Order.objects.aggregate(
    total=Count("id"),
    canceled=Count("id", filter=Q(status="canceled")),
    with_coupon=Count("id", filter=Q(coupon__isnull=False)),
)  # → {'total': 60, 'canceled': 7, 'with_coupon': 19}
```

```sql
SELECT lab_artist.name AS name, COUNT(lab_album.id) FILTER (
                                                            WHERE lab_album.format = 'vinyl') AS vinyls
FROM lab_artist
LEFT OUTER JOIN lab_album ON (lab_artist.id = lab_album.artist_id)
GROUP BY lab_artist.id, 1, lab_artist.country, lab_artist.formed_year, lab_artist.label_id,
         lab_artist.is_active
LIMIT 3
```

É o que faz o [resumo mensal](../drf/04-endpoints.md#resumo-mensal-de-pedidos) contar cada status em uma só query.

## `GROUP BY` com `values`

`values()` **antes** de `annotate()` define o agrupamento:

```python
list(Album.objects.order_by().values("format").annotate(n=Count("id"), average=Avg("price")).order_by("format"))
# → [{'format': 'cd', 'n': 12, 'average': Decimal('46.3000000000000')},
#    {'format': 'digital', 'n': 8, 'average': Decimal('23.5250000000000')},
#    {'format': 'vinyl', 'n': 10, 'average': Decimal('260.240000000000')}]
```

```sql
SELECT lab_album.format AS format, COUNT(lab_album.id) AS n
FROM lab_album
GROUP BY 1
ORDER BY 1 ASC
```

Um `order_by` explícito entra no agrupamento e desfaz os grupos:

```python
Album.objects.values("format").annotate(n=Count("id")).count()  # → 3
Album.objects.order_by("title").values("format").annotate(n=Count("id")).count()  # → 30
```

`Meta.ordering` não causa esse efeito: o Django a ignora em consultas agrupadas. Se o QuerySet vier de outra função, limpe a ordenação com `order_by()` antes de agrupar.

### Filtrar antes ou depois

`filter()` antes de `annotate()` vira `WHERE`; depois, sobre a annotation, vira `HAVING`:

```python
by_city = Customer.objects.values("city").annotate(n=Count("id")).order_by("-n", "city")
list(by_city.filter(n__gte=2))
# → [{'city': 'São Paulo', 'n': 4}, {'city': 'Rio de Janeiro', 'n': 2}]
```

```sql
SELECT lab_customer.city AS city, COUNT(lab_customer.id) AS n
FROM lab_customer
GROUP BY 1
HAVING COUNT(lab_customer.id) >= 2
ORDER BY 2 DESC, 1 ASC
```

## Somas infladas

Este é o erro mais traiçoeiro da ORM. Vamos somar as unidades vendidas de um álbum e contar suas reviews:

```python
sold = Q(order_items__order__status__in=["paid", "shipped"])
albums = Album.objects.filter(title="Ashen Throne")

albums.annotate(units=Sum("order_items__quantity", filter=sold)).get().units  # → 9
albums.annotate(reviews_n=Count("reviews")).get().reviews_n  # → 5

both = albums.annotate(units=Sum("order_items__quantity", filter=sold), reviews_n=Count("reviews")).get()
(both.units, both.reviews_n)  # → (45, 50)
```

Separadas, as contas estão certas. Juntas, ambas ficam erradas. O álbum tem duas relações "para muitos" no mesmo `SELECT`, e o `JOIN` combina **cada item vendido com cada review**.

### Três saídas

**1. `distinct=True`** funciona para `Count`:

```python
class LabelViewSet(LabModelViewSet):
    # distinct=True: dois JOINs "para muitos" no mesmo GROUP BY inflariam a contagem.
    queryset = Label.objects.annotate(
        artist_count=Count("artists", distinct=True),
        album_count=Count("albums", distinct=True),
    ).order_by("name")
    serializer_class = serializers.LabelSerializer
    filterset_class = filters.LabelFilter
    search_fields = ["name", "country"]
    ordering_fields = ["name", "founded_year", "artist_count", "album_count"]
```

<sub>[`views.py`, linhas 105-114](../codigo/views.py#L105-L114)</sub>

Aqui há dois `JOIN`s, mas cada artista e cada álbum é contado uma vez. Para `Sum` isso não serve: dois itens com a mesma quantidade virariam um só.

**2. Uma `Subquery` por métrica.** Funciona para qualquer agregação e é a escolha do gabarito. Veja [Subquery e Exists](05-subquery-e-exists.md#uma-métrica-por-subquery).

**3. Duas consultas** e a junção em Python. Simples e, às vezes, mais legível.

| Situação | Solução |
|---|---|
| Uma relação "para muitos" | `annotate` direto |
| Várias relações, só `Count` | `distinct=True` |
| Várias relações, com `Sum` ou `Avg` | `Subquery` |

## `annotate` seguido de `aggregate`

Dá para agregar uma annotation. Qual é a média de álbuns por artista?

```python
Artist.objects.annotate(n=Count("albums")).aggregate(average=Avg("n"))  # → {'average': 2.0}
```

O Django usa a primeira consulta como subconsulta da segunda. O [endpoint de estatísticas](../drf/04-endpoints.md#estatísticas-de-álbuns) calcula assim os totais.

## Expressões dentro da agregação

```python
OrderItem.objects.filter(order__status__in=["paid", "shipped"]).aggregate(revenue=Sum(F("quantity") * F("unit_price")))
# → {'revenue': Decimal('12176.6700000000')}
```

Ao misturar tipos (inteiro com decimal, por exemplo), o Django pode não saber o tipo do resultado. Informe-o com `output_field`:

```python
from django.db.models import DecimalField

money = DecimalField(max_digits=12, decimal_places=2)
revenue = Sum(F("quantity") * F("unit_price"), output_field=money)
```

## Armadilhas

- **`Count("campo")` ignora nulos.** `Count("coupon")` conta só pedidos com cupom.
- **Filtrar pela mesma relação que você agrega** muda o resultado conforme a ordem das chamadas. Prefira `filter=` dentro da agregação.
- **`len(queryset)`** traz todas as linhas; `count()` pede só o número.

## Experimente

1. Receita total por país do cliente.
2. Duração média das faixas por gênero. Um álbum com dois gêneros conta em ambos?
3. Provoque a soma inflada com `playlists` e `entries` e corrija-a de duas formas.

## Veja também

- [Subquery e Exists](05-subquery-e-exists.md) e [Expressões e funções](06-expressoes.md)
- [Desafio 11](../desafios.md#11-estatísticas-de-álbuns) e [desafio 15](../desafios.md#15-resumo-mensal)
- Oficial: [agregação](https://docs.djangoproject.com/en/6.1/topics/db/aggregation/), [combinar múltiplas agregações](https://docs.djangoproject.com/en/6.1/topics/db/aggregation/#combining-multiple-aggregations)

---

[← Relacionamentos e N+1](../orm/03-relacionamentos.md) · [Índice](../README.md) · [Subquery e Exists →](../orm/05-subquery-e-exists.md)
