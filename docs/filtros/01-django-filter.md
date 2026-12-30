# django-filter

Do atalho de uma linha aos filtros com lógica própria.

## Nível 1: `filterset_fields`

Lista simples, com igualdade:

```python
filterset_fields = ["format", "artist"]
```

Dicionário, com os lookups que você quiser:

```python
filterset_fields = {
    "price": ["gte", "lte"],
    "year": ["exact", "range"],
    "artist__country": ["iexact"],
}
```

Os parâmetros recebem o nome do lookup: `?price__gte=100&artist__country__iexact=brasil`. Só `exact` dispensa o sufixo. Valem os [lookups da ORM](../orm/01-querysets.md#lookups).

É rápido, mas os nomes expõem a estrutura do banco e não há lugar para lógica.

## Nível 2: `FilterSet`

Uma classe em `lab/filters.py`, ligada à view por `filterset_class`:

```python
from django_filters import rest_framework as filters


class AlbumFilter(filters.FilterSet):
    price_min = filters.NumberFilter(field_name="price", lookup_expr="gte")
    price_max = filters.NumberFilter(field_name="price", lookup_expr="lte")

    class Meta:
        model = Album
        fields = ["format", "artist"]
```

```python
class AlbumViewSet(viewsets.ModelViewSet):
    ...
    filterset_class = filters.AlbumFilter
```

Importe de `django_filters.rest_framework`, e não de `django_filters`: essa versão entende `true` e `false` em booleanos.

| Parte | Papel |
|---|---|
| Nome do atributo | O parâmetro na URL |
| `field_name` | O caminho na ORM; por padrão, o nome do atributo |
| `lookup_expr` | O lookup; por padrão, `exact` |
| `exclude=True` | Usa `exclude()` no lugar de `filter()` |
| `distinct=True` | Acrescenta `distinct()` |
| `method="nome"` | Chama um método do `FilterSet` |
| `label` | O texto no formulário do navegador da API |
| `Meta.fields` | Filtros criados a partir do model |

## Tipos de filtro

| Filtro | Aceita | No gabarito |
|---|---|---|
| `CharFilter` | Texto | `country`, `tag`, `genre` |
| `NumberFilter` | Números | `price_min`, `year_max` |
| `BooleanFilter` | `true`, `false` | `in_stock`, `has_reviews` |
| `DateFilter` | `2026-01-31` | `created_after` |
| `ChoiceFilter` | Um valor de `choices` | `status` de itens |
| `MultipleChoiceFilter` | Valores repetidos | `status` de pedidos |
| `ModelChoiceFilter` | ID existente | `artist` e `label`, criados por `Meta.fields` |
| `BaseInFilter` | Lista separada por vírgulas | — |
| `OrderingFilter` | Campos de ordenação | — (o projeto usa o do DRF) |

Um valor vazio (`?tag=`) é ignorado. Um inválido devolve 400.

## Receitas

### Intervalo

Dois filtros sobre o mesmo campo:

```python
year_min = filters.NumberFilter(field_name="year", lookup_expr="gte")
year_max = filters.NumberFilter(field_name="year", lookup_expr="lte")
```

### Data de um `DateTimeField`

```python
class OrderFilter(filters.FilterSet):
    # ?status=paid&status=shipped
    status = filters.MultipleChoiceFilter(choices=Order.Status.choices)
    created_after = filters.DateFilter(field_name="created_at", lookup_expr="date__gte")
    created_before = filters.DateFilter(field_name="created_at", lookup_expr="date__lte")
    has_coupon = filters.BooleanFilter(field_name="coupon", lookup_expr="isnull", exclude=True)

    class Meta:
        model = Order
        fields = ["customer"]
```

<sub>[`filters.py`, linhas 153-162](../codigo/filters.py#L153-L162)</sub>

`date__lte` compara só a parte da data, no fuso do projeto. Com `lte` direto, `2026-03-31` significaria meia-noite e o dia 31 ficaria quase todo de fora.

### Vários valores

`?status=paid&status=shipped` devolve pedidos em **qualquer** dos dois status. Um valor fora das opções é recusado:

```http
GET /api/orders/?status=perdido
```

Resposta `400`:

```jsonc
{
  "status": [ "Faça uma escolha válida. perdido não é uma das escolhas disponíveis." ]
}
```

### "Tem ou não tem", para colunas anuláveis

```python
has_label = filters.BooleanFilter(field_name="label", lookup_expr="isnull", exclude=True)
```

O nome positivo é mais claro que `label_isnull=false`, mas o lookup responde ao contrário. `exclude=True` faz a inversão:

| URL | ORM | Resultado |
|---|---|---|
| `?has_label=true` | `exclude(label__isnull=True)` | Com selo |
| `?has_label=false` | `exclude(label__isnull=False)` | Sem selo |

Funciona para `ForeignKey` e para o lado reverso de `OneToOne`. Para relações "para muitos", use um [método com `Exists`](#filtros-com-method).

### Dentro de JSON

```python
class ArtistProfileFilter(filters.FilterSet):
    members_min = filters.NumberFilter(field_name="members_count", lookup_expr="gte")
    members_max = filters.NumberFilter(field_name="members_count", lookup_expr="lte")
    # Lookup dentro do JSONField.
    city = filters.CharFilter(field_name="metadata__origin_city", lookup_expr="icontains")
    has_website = filters.BooleanFilter(method="filter_has_website")

    class Meta:
        model = ArtistProfile
        fields = ["artist"]

    def filter_has_website(self, queryset, name, value):
        return queryset.exclude(website="") if value else queryset.filter(website="")
```

<sub>[`filters.py`, linhas 68-80](../codigo/filters.py#L68-L80)</sub>

`field_name="metadata__origin_city"` percorre o JSON como se fosse uma relação. Veja [JSONField](../orm/01-querysets.md#dentro-de-um-jsonfield).

## Filtros com `method`

Para o que não cabe em um lookup. A assinatura é sempre a mesma:

```python
def filter_in_stock(self, queryset, name, value):
    ...
    return queryset
```

- **`queryset`**: o resultado dos filtros anteriores.
- **`name`**: o `field_name` do filtro. Permite que um método sirva a vários.
- **`value`**: já convertido (`True`, `Decimal`, `date`).
- **Retorno:** um queryset. O método não é chamado quando o parâmetro não veio.

```python
class AlbumFilter(filters.FilterSet):
    price_min = filters.NumberFilter(field_name="price", lookup_expr="gte")
    price_max = filters.NumberFilter(field_name="price", lookup_expr="lte")
    year_min = filters.NumberFilter(field_name="year", lookup_expr="gte")
    year_max = filters.NumberFilter(field_name="year", lookup_expr="lte")
    rating_min = filters.NumberFilter(field_name="average_rating", lookup_expr="gte")
    genre = filters.CharFilter(method="filter_genre", label="Gênero (slug, com subgêneros)")
    tag = filters.CharFilter(field_name="tags__slug")
    in_stock = filters.BooleanFilter(method="filter_in_stock")
    has_reviews = filters.BooleanFilter(method="filter_has_reviews")

    class Meta:
        model = Album
        fields = ["format", "artist", "label"]

    def filter_genre(self, queryset, name, value):
        # Um álbum pode casar por vários gêneros da árvore: distinct() evita repetição.
        return queryset.filter(genres__in=Genre.objects.with_descendants(value)).distinct()

    def filter_in_stock(self, queryset, name, value):
        return queryset.filter(Q(stock__gt=0) if value else Q(stock=0))

    def filter_has_reviews(self, queryset, name, value):
        return filter_exists(queryset, Review.objects.filter(album=OuterRef("pk")), value)
```

<sub>[`filters.py`, linhas 83-106](../codigo/filters.py#L83-L106)</sub>

**`filter_genre`** inclui os subgêneros com [`with_descendants`](../orm/02-q-e-f.md#q-no-gabarito). `distinct()` é necessário porque um álbum pode ter dois gêneros da mesma família.

**`filter_in_stock`** escolhe entre duas condições. Um `lookup_expr="gt"` não serviria, pois `value` é um booleano.

**`filter_has_reviews`** usa `Exists`, por meio da função auxiliar:

```python
def filter_exists(queryset, related, value):
    """Mantém as linhas que têm (value=True) ou não têm registros relacionados."""
    condition = Exists(related)
    return queryset.filter(condition if value else ~condition)
```

<sub>[`filters.py`, linhas 21-24](../codigo/filters.py#L21-L24)</sub>

Atenção ao inverter: `is_empty=true` significa **não** ter entradas.

```python
def filter_is_empty(self, queryset, name, value):
    entries = PlaylistTrack.objects.filter(playlist=OuterRef("pk"))
    return filter_exists(queryset, entries, not value)
```

<sub>[`filters.py`, linhas 127-129](../codigo/filters.py#L127-L129)</sub>

## Testar um `FilterSet` no shell

Não é preciso subir o servidor (exige o [gabarito](../codigo/README.md) ou os seus filtros em `lab/filters.py`):

```python
from lab.filters import AlbumFilter

f = AlbumFilter({"format": "vinyl", "price_max": "200"}, queryset=Album.objects.all())
f.is_valid()  # → True
[a.title for a in f.qs]
# → ['Chão de Brasa', 'Concrete Bloom', 'No Exit, No Refund', 'Winter Liturgy']

AlbumFilter({"price_max": "abc"}, queryset=Album.objects.all()).errors.as_data()["price_max"][0].messages
# → ['Informe um número.']
```

`f.qs` é um queryset comum: `print(f.qs.query)` mostra o SQL.

## Armadilhas

- **O nome do método é texto.** Um erro de digitação em `method="..."` só aparece quando o filtro é usado.
- **`Meta.fields` com relações** carrega as opções no formulário do navegador da API. Com muitos registros, a página fica lenta.
- **Vários filtros na mesma relação "para muitos"** são aplicados em chamadas separadas, cada um com o seu `JOIN`. Veja [Filtros encadeados](../orm/01-querysets.md#filtros-encadeados-em-relações-para-muitos).

## Experimente

1. `?decade=1970`, com um `method`.
2. `?ids=1,2,3`, combinando `BaseInFilter` e `NumberFilter`.
3. `?min_reviews=3`, anotando dentro do método.

## Veja também

- [Referência dos filtros](03-referencia.md)
- [Q e F](../orm/02-q-e-f.md) e [Subquery e Exists](../orm/05-subquery-e-exists.md)
- Oficial: [`FilterSet`](https://django-filter.readthedocs.io/en/stable/ref/filterset.html), [tipos de filtro](https://django-filter.readthedocs.io/en/stable/ref/filters.html), [dicas](https://django-filter.readthedocs.io/en/stable/guide/tips.html)

---

[← Visão geral dos filtros](../filtros/README.md) · [Índice](../README.md) · [Busca e ordenação →](../filtros/02-busca-e-ordenacao.md)
