# Q e F

`Q` compõe condições. `F` se refere a uma coluna, sem trazer o valor para o Python.

## Q: condições como objetos

Argumentos de `filter()` são unidos com `E`. Para `OU` e negação, use `Q`:

| Operador | Significado |
|---|---|
| `Q(a) & Q(b)` | E |
| `Q(a) \| Q(b)` | OU |
| `~Q(a)` | NÃO |
| `Q(a) ^ Q(b)` | Um ou outro, não ambos |

```python
deal = Q(price__lt=30) | Q(stock__gte=500)
Album.objects.filter(deal, year__gte=2015).count()  # → 5
```

```sql
SELECT lab_album.title AS title
FROM lab_album
WHERE ((lab_album.price < '30'
        OR lab_album.stock >= 500)
       AND lab_album.year >= 2015)
ORDER BY 1 ASC, lab_album.id ASC
```

Objetos `Q` vêm antes dos argumentos nomeados.

### Montar condições dinamicamente

Como `Q` é um objeto, dá para construí-lo aos poucos:

```python
terms = ["ana", "bruno", "lucía"]
condition = Q()
for term in terms:
    condition |= Q(name__icontains=term)

list(Customer.objects.filter(condition).values_list("name", flat=True))
# → ['Ana Beatriz Lima', 'Bruno Carvalho', 'Lucía Herrera']
```

`Q()` vazio não filtra nada. Se a lista de termos puder estar vazia, trate esse caso, ou você devolverá a tabela inteira.

### Q no gabarito

Um gênero, seus filhos e netos:

```python
def with_descendants(self, slug):
    """Gênero `slug` e seus filhos e netos (a árvore do projeto tem 3 níveis)."""
    return self.filter(
        Q(slug=slug) | Q(parent__slug=slug) | Q(parent__parent__slug=slug)
    )
```

<sub>[`querysets.py`, linhas 138-142](../codigo/querysets.py#L138-L142)</sub>

**Retorno:** um QuerySet de `Genre`. O [filtro de gênero](../filtros/03-referencia.md#álbuns) o usa como subconsulta em `genres__in`, para que `?genre=rock` encontre também os álbuns de Thrash Metal. A abordagem serve para uma árvore de profundidade conhecida; para profundidade livre seria preciso uma consulta recursiva.

Sem comentário, seja `NULL` ou texto vazio:

```python
def filter_has_comment(self, queryset, name, value):
    empty = Q(comment__isnull=True) | Q(comment="")
    return queryset.exclude(empty) if value else queryset.filter(empty)
```

<sub>[`filters.py`, linhas 182-184](../codigo/filters.py#L182-L184)</sub>

## F: comparar colunas

`F("campo")` vira o nome da coluna no SQL:

```python
OrderItem.objects.filter(unit_price__lt=F("album__price")).count()  # → 67
```

```sql
SELECT lab_orderitem.id AS id
FROM lab_orderitem
INNER JOIN lab_album ON (lab_orderitem.album_id = lab_album.id)
WHERE lab_orderitem.unit_price < (lab_album.price)
ORDER BY lab_orderitem.order_id ASC, 1 ASC
```

São itens vendidos abaixo do preço atual do álbum. `F` atravessa relações e aceita aritmética:

```python
OrderItem.objects.filter(unit_price__lte=F("album__price") * 0.92).count()  # → 36
Artist.objects.filter(albums__year__gte=F("formed_year") + 30).distinct().count()  # → 1
```

### F em `annotate`

```python
item = OrderItem.objects.annotate(line_total=F("quantity") * F("unit_price")).order_by("-line_total").first()
item.line_total  # → Decimal('664.800000000000')
```

O decimal vem com casas extras porque o SQLite calcula em ponto flutuante. O `DecimalField` do serializer arredonda para duas casas.

### F em `update`

```python
Album.objects.filter(format="cd").update(price=F("price") * 2)  # → 12
```

O cálculo acontece no banco, em um único comando, sem o risco de sobrescrever outra alteração. Veja [Escrita e integridade](09-escrita.md#atualizar-com-f).

### F em ordenação e constraints

- `order_by(F("release_date").desc(nulls_last=True))`
- `CheckConstraint(condition=~Q(parent=F("id")))` em [`Genre`](../02-modelos.md#constraints)

## NULL não é igual a nada

Em SQL, comparar com `NULL` resulta em "desconhecido", e a linha não passa pelo filtro:

```python
Order.objects.count()  # → 60
Order.objects.filter(coupon="VINIL20").count()  # → 3
Order.objects.exclude(coupon="VINIL20").count()  # → 57
```

As duas últimas somam o total porque o Django acrescenta um `IS NOT NULL` ao negar:

```sql
SELECT lab_order.id AS id
FROM lab_order
WHERE NOT (lab_order.coupon = 'VINIL20'
           AND lab_order.coupon IS NOT NULL)
ORDER BY lab_order.created_at DESC, 1 DESC
```

O mesmo vale para `F`. A condição abaixo parece sempre verdadeira, mas os dois artistas sem `formed_year` ficam de fora:

```python
Artist.objects.filter(formed_year__gt=F("formed_year") - 1).count()  # → 13
Artist.objects.count()  # → 15
```

## Armadilhas

- **`filter(a or b)`** não faz o que parece: o Python avalia `a or b` antes e passa só um dos valores. Use `|`.
- **Precedência:** `|` e `&` pedem parênteses quando misturados com comparações.
- **`|` entre relações "para muitos"** pode repetir linhas. Use [`distinct()`](01-querysets.md#linhas-repetidas-e-distinct).

## Experimente

1. Pedidos com cupom **ou** de clientes VIP, exceto os cancelados.
2. Álbuns lançados no mesmo ano em que o artista se formou, ou até 3 anos depois.
3. Reescreva `with_descendants` para aceitar vários slugs.

## Veja também

- [Expressões e funções](06-expressoes.md): `Q` dentro de `When` e de agregações
- [Filtros com `method`](../filtros/01-django-filter.md#filtros-com-method)
- [Desafio 3](../desafios.md#3-filtros-por-relacionamento)
- Oficial: [objetos Q](https://docs.djangoproject.com/en/6.1/topics/db/queries/#complex-lookups-with-q-objects), [expressões F](https://docs.djangoproject.com/en/6.1/ref/models/expressions/#f-expressions)

---

[← QuerySets](../orm/01-querysets.md) · [Índice](../README.md) · [Relacionamentos e N+1 →](../orm/03-relacionamentos.md)
