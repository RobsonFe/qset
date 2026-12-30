# Subquery e Exists

Uma subconsulta calcula algo para cada linha da consulta principal, sem `JOIN` e, portanto, sem repetir linhas nem inflar somas.

## `OuterRef` e `Subquery`

`OuterRef("campo")` se refere a uma coluna da consulta **de fora**. O QuerySet que o contém só funciona dentro de outro:

```python
last_order = Order.objects.filter(customer=OuterRef("pk")).order_by("-created_at")
customers = Customer.objects.annotate(last_order_at=Subquery(last_order.values("created_at")[:1]))
customers.get(name="Ana Beatriz Lima").last_order_at
# → datetime.datetime(2026, 5, 3, 16, 2, tzinfo=datetime.timezone.utc)
customers.get(name="William Dantas").last_order_at is None  # → True
```

```sql
SELECT lab_customer.name AS name,

  (SELECT U0.status AS status
   FROM lab_order U0
   WHERE U0.customer_id = (lab_customer.id)
   ORDER BY U0.created_at DESC
   LIMIT 1) AS last_status
FROM lab_customer
ORDER BY 1 ASC, lab_customer.id ASC
```

Duas exigências para uma subconsulta usada como valor:

- **uma coluna:** `.values("created_at")`
- **no máximo uma linha:** `[:1]`, ou uma agregação

Sem resultado, o valor é `NULL`, que chega como `None`.

Sozinho, um QuerySet com `OuterRef` não pode ser avaliado:

```python
list(last_order)
# → ValueError: This queryset contains a reference to an outer query and may only be used in a subquery.
```

## Exists

Responde "há algum registro?" e para no primeiro que encontrar:

```python
reviews = Review.objects.filter(album=OuterRef("pk"))
Album.objects.filter(Exists(reviews)).count()  # → 25
Album.objects.filter(~Exists(reviews)).count()  # → 5
```

```sql
SELECT lab_album.title AS title
FROM lab_album
WHERE EXISTS
    (SELECT 1 AS a
     FROM lab_review U0
     WHERE U0.album_id = (lab_album.id)
     LIMIT 1)
ORDER BY 1 ASC, lab_album.id ASC
```

Compare com `filter(reviews__isnull=False)`, que faz um `JOIN` e exige `distinct()`:

```python
Album.objects.filter(reviews__isnull=False).count()  # → 80
```

`Exists` aceita qualquer condição na subconsulta, e também serve em `annotate`:

```python
five_stars = Review.objects.filter(album=OuterRef("pk"), rating=5)
album = Album.objects.annotate(has_five_stars=Exists(five_stars)).get(title="Windfall")
album.has_five_stars  # → True
```

### No gabarito

Uma função atende a todos os filtros `has_*`:

```python
def filter_exists(queryset, related, value):
    """Mantém as linhas que têm (value=True) ou não têm registros relacionados."""
    condition = Exists(related)
    return queryset.filter(condition if value else ~condition)
```

<sub>[`filters.py`, linhas 21-24](../codigo/filters.py#L21-L24)</sub>

- **`queryset`**: a lista a filtrar.
- **`related`**: um QuerySet com `OuterRef`, que descreve o que procurar.
- **`value`**: `True` mantém quem tem; `False`, quem não tem.
- **Retorno:** o QuerySet filtrado, sem linhas repetidas.

Seu uso em [`has_reviews`, `has_albums`, `has_orders` e `is_empty`](../filtros/03-referencia.md).

## Uma métrica por subquery

Em [Agregação](04-agregacao.md#somas-infladas) vimos que somar duas relações no mesmo `annotate` infla os números. A correção é agregar cada relação na sua própria subconsulta.

O padrão tem uma sutileza. `aggregate()` executa na hora, então não pode conter `OuterRef`. A agregação precisa ser escrita como `values().annotate().values()`:

```python
from django.db.models import IntegerField

per_album = (
    Review.objects.filter(album=OuterRef("pk"))  # 1. só as reviews deste álbum
    .order_by()                                  # 2. remove qualquer ordenação 
    .values("album")                             # 3. agrupa por álbum: um único grupo
    .annotate(value=Count("pk"))                 # 4. agrega o grupo
    .values("value")                             # 5. deixa uma só coluna
)
albums = Album.objects.annotate(review_count=Coalesce(Subquery(per_album), 0))
albums.get(title="Ashen Throne").review_count  # → 5
albums.get(title="Vector Zero").review_count  # → 0
```

O passo 2 é uma proteção: se o QuerySet recebido tiver um `order_by` explícito, o campo entra no `GROUP BY`, cria vários grupos e a contagem sai errada, [sem nenhum erro](04-agregacao.md#group-by-com-values). O `Coalesce` troca o `NULL` de quem não tem reviews por 0.

### `group_subquery`, a versão reutilizável

```python
def group_subquery(queryset, group_by, aggregate, output_field, default=0):
    """Agrega `queryset` (já filtrado por OuterRef) num único valor por linha externa."""
    subquery = Subquery(
        queryset.order_by().values(group_by).annotate(value=aggregate).values("value"),
        output_field=output_field,
    )
    if default is None:
        return subquery
    return Coalesce(subquery, Value(default), output_field=output_field)
```

<sub>[`querysets.py`, linhas 33-41](../codigo/querysets.py#L33-L41)</sub>

| Parâmetro | Papel |
|---|---|
| `queryset` | Já filtrado por `OuterRef` |
| `group_by` | A coluna que identifica o grupo, a mesma do `OuterRef` |
| `aggregate` | `Count(...)`, `Sum(...)`, `Avg(...)` |
| `output_field` | Tipo do resultado; necessário em contas com decimais |
| `default` | Valor sem registros. `None` mantém o `NULL` |

**Retorno:** uma expressão, para usar em `annotate()` ou `update()`. Ela não executa nada sozinha.

`default=None` existe por causa da nota média: um álbum sem reviews não tem nota 0, tem nota **desconhecida**.

As métricas completas estão em [`with_stats`](08-managers.md#albumquerysetwith_stats).

## Subconsulta em `IN`

Passar um QuerySet a `__in` cria uma subconsulta, em uma só ida ao banco:

```python
metal = Genre.objects.filter(parent__slug="heavy-metal")
Album.objects.filter(genres__in=metal).distinct().count()  # → 8
```

```sql
SELECT DISTINCT lab_album.title AS title, lab_album.id
FROM lab_album
INNER JOIN lab_album_genres ON (lab_album.id = lab_album_genres.album_id)
WHERE lab_album_genres.genre_id IN
    (SELECT U0.id
     FROM lab_genre U0
     INNER JOIN lab_genre U1 ON (U0.parent_id = U1.id)
     WHERE U1.slug = 'heavy-metal')
ORDER BY 1 ASC, lab_album.id ASC
```

Se você passar uma **lista**, serão duas queries, e a lista viaja como parâmetros.

## Qual usar

| Quero | Use |
|---|---|
| Saber se existe | `Exists` |
| Um campo do registro mais recente, maior etc. | `Subquery(...values("x")[:1])` |
| Vários campos desse registro | [`Prefetch`](03-relacionamentos.md#prefetch-controlar-a-segunda-query) com fatia, ou uma `Subquery` por campo |
| Somas e contagens de várias relações | Uma `Subquery` agregada por relação |
| Posição ou top N por grupo | [Window functions](07-window.md) |

## Armadilhas

- **Subconsulta correlacionada roda por linha.** Com índice na chave estrangeira, que o Django cria sozinho, costuma ser rápida. Confirme com [`explain()`](../ferramentas.md#explain).
- **`OuterRef` aninhado:** para alcançar dois níveis acima, use `OuterRef(OuterRef("pk"))`.

## Experimente

1. Anote em cada artista o título do álbum mais caro.
2. Liste os clientes que compraram algum vinil, com `Exists`.
3. Troque o `.order_by()` do exemplo de `review_count` por `.order_by("rating")` e compare os números.

## Veja também

- [Managers e QuerySets próprios](08-managers.md), onde essas peças são reunidas
- [Desafio 3](../desafios.md#3-filtros-por-relacionamento), [11](../desafios.md#11-estatísticas-de-álbuns) e [14](../desafios.md#14-gastos-por-cliente)
- Oficial: [`Subquery`](https://docs.djangoproject.com/en/6.1/ref/models/expressions/#subquery-expressions), [`Exists`](https://docs.djangoproject.com/en/6.1/ref/models/expressions/#exists-subqueries), [agregação em subconsultas](https://docs.djangoproject.com/en/6.1/ref/models/expressions/#using-aggregates-within-a-subquery-expression)

---

[← Agregação](../orm/04-agregacao.md) · [Índice](../README.md) · [Expressões e funções →](../orm/06-expressoes.md)
