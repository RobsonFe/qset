# QuerySets

Um QuerySet descreve uma consulta. Entender quando ele de fato vai ao banco é a base de todo o resto.

## Preguiçoso até a última hora

Montar um QuerySet não executa nada. Cada método devolve um **novo** QuerySet:

```python
vinyls = Album.objects.filter(format="vinyl")   # nenhuma query
cheap = vinyls.filter(price__lt=200)            # nenhuma query; vinyls não mudou
[a.title for a in cheap]                        # agora sim, 1 query
# → ['Chão de Brasa', 'Concrete Bloom', 'No Exit, No Refund', 'Winter Liturgy']
```

A consulta roda quando você itera, usa `list()`, `len()`, `bool()`, imprime o QuerySet ou o fatia com passo. O resultado fica em cache **naquele objeto**:

```python
from django.db import connection
from django.test.utils import CaptureQueriesContext

with CaptureQueriesContext(connection) as queries:
    len(cheap)          # usa o cache da iteração anterior
    cheap.count()       # usa o cache também
    cheap.filter(stock=0).count()   # QuerySet novo: vai ao banco

len(queries)  # → 1
```

Para ver o SQL sem executar, imprima `query`. É uma aproximação para leitura, sem as aspas dos parâmetros:

```python
str(Tag.objects.filter(slug="cult").values("id").query)
# → 'SELECT "lab_tag"."id" AS "id" FROM "lab_tag" WHERE "lab_tag"."slug" = cult ORDER BY "lab_tag"."name" ASC'
```

## Buscar

| Método | Devolve | Se não encontrar |
|---|---|---|
| `filter(...)`, `exclude(...)` | QuerySet | QuerySet vazio |
| `get(...)` | Um objeto | `DoesNotExist` (ou `MultipleObjectsReturned`) |
| `first()`, `last()` | Um objeto | `None` |
| `exists()` | `bool` | `False` |
| `count()` | `int` | `0` |

```python
Album.objects.get(title="Não existe")  # → DoesNotExist: Album matching query does not exist.
Album.objects.get(title="Chão de Brasa")
# → MultipleObjectsReturned: get() returned more than one Album -- it returned 2!
Album.objects.filter(title="Não existe").first() is None  # → True
```

"Chão de Brasa" existe em vinil e CD, por isso `get()` falha.

Prefira `exists()` a `count() > 0`: o banco para no primeiro registro.

```sql
SELECT 1 AS a
FROM lab_album
WHERE lab_album.stock = 0
LIMIT 1
```

## Lookups

O formato é `campo__lookup=valor`. Sem lookup, vale `exact`.

| Lookup | Significado | Exemplo |
|---|---|---|
| `exact`, `iexact` | Igual, sem diferenciar maiúsculas | `country__iexact="brasil"` |
| `contains`, `icontains` | Contém | `title__icontains="live"` |
| `startswith`, `endswith` | Começa ou termina com | `email__endswith="@example.com"` |
| `in` | Está na lista ou subconsulta | `status__in=["paid", "shipped"]` |
| `gt`, `gte`, `lt`, `lte` | Comparações | `price__gte=100` |
| `range` | Entre dois valores, inclusive | `year__range=(1970, 1979)` |
| `isnull` | É `NULL` | `label__isnull=True` |
| `date`, `year`, `month` | Parte da data | `created_at__year=2026` |
| `regex`, `iregex` | Expressão regular | `title__regex=r"^The "` |

```python
Album.objects.filter(year__range=(1970, 1979)).count()  # → 6
Order.objects.filter(created_at__year=2026, created_at__month=3).count()  # → 4
```

No SQLite, `contains` ignora maiúsculas **apenas para letras ASCII**, e `icontains` também não casa `Ã` com `ã`:

```python
Album.objects.filter(title__contains="meridian").count()  # → 1
Album.objects.filter(title__icontains="CHÃO").count()  # → 0
Album.objects.filter(title__icontains="Chão").count()  # → 2
```

### Atravessando relações

`__` também segue relações, quantas forem necessárias:

```python
Track.objects.filter(album__artist__country="Brasil").count()  # → 47
```

```sql
SELECT lab_track.title AS title
FROM lab_track
INNER JOIN lab_album ON (lab_track.album_id = lab_album.id)
INNER JOIN lab_artist ON (lab_album.artist_id = lab_artist.id)
WHERE lab_artist.country = 'Brasil'
ORDER BY lab_track.album_id ASC, lab_track.track_number ASC
LIMIT 5
```

### Dentro de um `JSONField`

`ArtistProfile.metadata` é JSON. Chaves viram lookups:

```python
profiles = ArtistProfile.objects.values_list("artist__name", flat=True)
list(profiles.filter(metadata__origin_city="Recife"))  # → ['Marina Solaris']
list(profiles.filter(metadata__awards__gte=4))
# → ['Iron Meridian', 'Marina Solaris', 'Quarteto Maré Alta']
list(profiles.filter(metadata__social__instagram="@lumendrift"))  # → ['Lumen Drift']
profiles.filter(metadata__has_key="awards").count()  # → 9
list(profiles.filter(metadata__instruments__0="piano"))  # → ['Nadia Verano']
```

O SQLite não oferece `contains` nem `contained_by` para JSON:

```python
list(profiles.filter(metadata__contains={"awards": 2}))
# → NotSupportedError: contains lookup is not supported on this database backend.
```

## Filtros encadeados em relações "para muitos"

Há uma diferença importante entre uma chamada e duas:

```python
# A mesma review tem nota 5 E foi escrita pela Eduarda
Album.objects.filter(reviews__rating=5, reviews__customer__name="Eduarda Martins").distinct().count()
# → 5

# Alguma review tem nota 5 e alguma review (talvez outra) é da Eduarda
Album.objects.filter(reviews__rating=5).filter(reviews__customer__name="Eduarda Martins").distinct().count()
# → 6
```

No segundo caso o Django faz **dois** `JOIN` com a tabela de reviews.

### `exclude` em relações "para muitos"

`exclude(reviews__rating=1)` remove álbuns que têm **alguma** nota 1, inclusive mantendo os que não têm review:

```python
Album.objects.exclude(reviews__rating=1).count()  # → 27
Album.objects.filter(reviews__rating__gt=1).distinct().count()  # → 24
```

## Linhas repetidas e `distinct()`

Filtrar por uma relação "para muitos" pode devolver o mesmo objeto mais de uma vez:

```python
rows = Album.objects.filter(tags__slug__in=["classico", "cult"])
rows.count()  # → 15
rows.distinct().count()  # → 12
```

Um álbum com as duas tags aparece duas vezes no `JOIN`. `distinct("campo")` só existe no PostgreSQL. Outra saída, sem `JOIN`, é [`Exists`](05-subquery-e-exists.md#exists).

## Escolher as colunas

| Método | Cada linha é |
|---|---|
| (nenhum) | Uma instância do model |
| `values("a", "b")` | Um dicionário |
| `values_list("a", "b")` | Uma tupla |
| `values_list("a", flat=True)` | O próprio valor |
| `only("a")`, `defer("a")` | Uma instância com colunas adiadas |

```python
Label.objects.values("name", "country").first()
# → {'name': 'Aurora Records', 'country': 'Brasil'}
Label.objects.values_list("name", "country").first()  # → ('Aurora Records', 'Brasil')
list(Tag.objects.values_list("slug", flat=True)[:3])  # → ['ao-vivo', 'classico', 'conceitual']
```

Cuidado com `only()`: acessar um campo adiado dispara uma query por objeto.

## Ordenar e fatiar

```python
list(Album.objects.order_by("-price", "title").values_list("title", flat=True)[:3])
# → ['Canções do Cais', 'After Hours at Pier 9', 'Orbit of Small Things']
```

Fatiar vira `LIMIT/OFFSET`. Sem um critério de desempate, a ordem entre valores iguais não é garantida e a paginação pode repetir ou pular linhas. Termine com um campo único: `order_by("-price", "id")`.

Com nulos, diga onde eles ficam:

```python
rated = Album.objects.order_by(F("average_rating").desc(nulls_last=True), "id")
rated.values_list("title", "average_rating").first()
# → ('Orbit of Small Things', Decimal('5.00'))
```

`Meta.ordering` define a ordem padrão. `order_by()` sem argumentos remove qualquer ordenação, o que importa em [agregações](04-agregacao.md#group-by-com-values).

## Combinar

```python
brazil = Artist.objects.filter(country="Brasil").values_list("name", flat=True)
inactive = Artist.objects.filter(is_active=False).values_list("name", flat=True)
brazil.union(inactive).count()  # → 7
```

Há também `intersection()` e `difference()`. Depois de uma dessas operações quase nenhum método além de `order_by`, `values` e fatias é permitido. Quando possível, combine condições com [`Q`](02-q-e-f.md).

## Experimente

1. Liste as cidades de clientes sem repetição, em ordem alfabética.
2. Encontre as faixas com mais de 10 minutos e o nome do artista, numa única query.
3. Compare o SQL de `filter(a).filter(b)` e `filter(a, b)` em um campo próprio do model e em uma relação.

## Veja também

- [Q e F](02-q-e-f.md) para condições com `OU`
- [django-filter](../filtros/01-django-filter.md), que expõe esses lookups na URL
- [Ferramentas](../ferramentas.md) para contar e inspecionar queries
- Oficial: [fazendo consultas](https://docs.djangoproject.com/en/6.1/topics/db/queries/), [lookups](https://docs.djangoproject.com/en/6.1/ref/models/querysets/#field-lookups), [JSONField](https://docs.djangoproject.com/en/6.1/topics/db/queries/#querying-jsonfield), [notas do SQLite](https://docs.djangoproject.com/en/6.1/ref/databases/#sqlite-notes)

---

[← Models e relacionamentos](../02-modelos.md) · [Índice](../README.md) · [Q e F →](../orm/02-q-e-f.md)
