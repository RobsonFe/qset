# Expressões e funções

Lógica condicional, tratamento de nulos, datas e textos calculados pelo banco.

## `Case` e `When`

O `if/elif/else` do SQL. A primeira condição verdadeira vence:

```python
from django.db.models import CharField

albums = Album.objects.annotate(
    band=Case(
        When(price__gte=200, then=Value("premium")),
        When(price__gte=50, then=Value("padrão")),
        default=Value("barato"),
        output_field=CharField(),
    )
)
list(albums.order_by().values("band").annotate(n=Count("id")).order_by("band"))
# → [{'band': 'barato', 'n': 16},
#    {'band': 'padrão', 'n': 8},
#    {'band': 'premium', 'n': 6}]
```

```sql
SELECT lab_album.title AS title,
       CASE WHEN lab_album.price >= '200' THEN 'premium' WHEN lab_album.price >= '50' THEN 'padrão' ELSE 'barato'
       END AS band
FROM lab_album
ORDER BY 1 ASC, lab_album.id ASC
LIMIT 3
```

- **`When(condição, then=...)`** aceita os mesmos argumentos de `filter()`, inclusive `Q`.
- **`then`** interpreta texto como **nome de campo**. Para um valor literal, use `Value("texto")`.
- **Sem `default`**, o resultado é `NULL`.

### Ordem personalizada

```python
priority = Case(When(status="pending", then=0), When(status="paid", then=1), default=2)
statuses = Order.objects.order_by(priority, "id").values_list("status", flat=True)
list(statuses[:12])
# → ['pending',
#    'pending',
#    'pending',
#    'pending',
#    'pending',
#    'pending',
#    'pending',
#    'pending',
#    'pending',
#    'pending',
#    'paid',
#    'paid']
```

### Em `update`

```python
from decimal import Decimal

Album.objects.update(price=Case(When(stock=0, then=F("price")), default=F("price") * Decimal("0.9")))
# → 30
```

Um comando aplica regras diferentes a cada linha. Use `Decimal("0.9")`, e não `0.9`: multiplicar um decimal por `float` lança `FieldError`, porque o Django não sabe qual seria o tipo do resultado.

### No gabarito

Os clientes são classificados pelo total gasto:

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

`total_spent` vem de outra annotation, [`with_spending`](08-managers.md#customerquerysetwith_spending). Uma annotation pode usar as anteriores. O resultado comentado está em [Gastos por cliente](../drf/04-endpoints.md#gastos-por-cliente).

## `Coalesce`: o primeiro não nulo

```python
orders = Order.objects.annotate(coupon_label=Coalesce("coupon", Value("sem cupom")))
orders.filter(coupon=None).first().coupon_label  # → 'sem cupom'
```

Aceita quantos argumentos você quiser. O selo do álbum ou, na falta dele, o do artista:

```python
albums = Album.objects.annotate(label_name=Coalesce("label__name", "artist__label__name", Value("independente")))
albums.get(title="Vector Zero").label_name  # → 'Neon Circuit'
albums.get(title="Windfall").label_name  # → 'independente'
```

Todos os argumentos devem ter tipos compatíveis. Com decimais, informe `output_field`.

O inverso é `NullIf(a, b)`, que devolve `NULL` quando os dois são iguais. Serve para tratar texto vazio como ausência e para evitar divisão por zero:

```python
from django.db.models import TextField
from django.db.models.functions import NullIf

text = Coalesce(NullIf("comment", Value("")), Value("(sem comentário)"), output_field=TextField())
Review.objects.annotate(text=text).filter(text="(sem comentário)").count()  # → 13
```

## `Value` e `ExpressionWrapper`

`Value` leva um literal para dentro de uma expressão. `ExpressionWrapper` define o tipo de uma conta que o Django não consegue deduzir:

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

O segundo `annotate()` existe porque `F("subtotal")` precisa que a annotation já esteja definida.

## Datas

| Função | Resultado | Uso |
|---|---|---|
| `TruncMonth`, `TruncYear`, `TruncDate` | Data arredondada para baixo | Agrupar por período |
| `ExtractYear`, `ExtractMonth`, `ExtractWeekDay` | Número | Comparar meses de anos diferentes |
| `Now()` | Momento atual no banco | Comparações |

```python
months = (
    Order.objects.annotate(month=TruncMonth("created_at"))
    .order_by()
    .values("month")
    .annotate(n=Count("id"))
    .order_by("month")
)
[(m["month"].strftime("%Y-%m"), m["n"]) for m in months[:3]]
# → [('2025-06', 3), ('2025-07', 4), ('2025-08', 3)]
```

Diferença entre datas é uma `DurationField`:

```python
from django.db.models import DurationField, ExpressionWrapper

waited = ExpressionWrapper(F("created_at") - F("customer__registered_at"), output_field=DurationField())
Order.objects.annotate(waited=waited).order_by("id").first().waited.days  # → 55
```

`TruncMonth` usa o fuso de `TIME_ZONE`. Um pedido de 1º de março às 01:00 UTC pertence a **fevereiro** no Recife (UTC-3).

## Texto e números

```python
from django.db.models.functions import Concat, Length, Lower, Round, Upper

Album.objects.annotate(full=Concat("artist__name", Value(" - "), "title")).get(title="Windfall").full
# → 'Static Orchard - Windfall'
list(Track.objects.annotate(size=Length("title")).order_by("-size", "id").values_list("title", "size")[:2])
# → [('Estrada em Chamas', 17), ('Cidade em Chamas', 16)]
Review.objects.aggregate(average=Round(Avg("rating"), 2))  # → {'average': 3.81}
```

As funções também funcionam em `order_by(Lower("name"))`. No SQLite, `Lower` e `Upper` só alteram letras ASCII.

## Onde cabe uma expressão

`annotate`, `aggregate`, `filter`, `order_by`, `update`, `values`, dentro de `When`, `Subquery` e `Window`, e em constraints e índices.

Para filtrar por um cálculo que você não precisa no resultado, use `alias()`, que não o inclui no `SELECT`:

```python
Album.objects.alias(size=Length("title")).filter(size__lt=10).values_list("title", flat=True).first()
# → 'Windfall'
```

## Experimente

1. Classifique as faixas em curta, média e longa e conte cada grupo.
2. Agrupe os pedidos por dia da semana.
3. Calcule o percentual médio de desconto dos pedidos com cupom.

## Veja também

- [Agregação condicional](04-agregacao.md#agregação-condicional)
- [Desafio 14](../desafios.md#14-gastos-por-cliente) e [desafio 15](../desafios.md#15-resumo-mensal)
- Oficial: [expressões condicionais](https://docs.djangoproject.com/en/6.1/ref/models/conditional-expressions/), [funções de banco](https://docs.djangoproject.com/en/6.1/ref/models/database-functions/), [expressões](https://docs.djangoproject.com/en/6.1/ref/models/expressions/)

---

[← Subquery e Exists](../orm/05-subquery-e-exists.md) · [Índice](../README.md) · [Window functions →](../orm/07-window.md)
