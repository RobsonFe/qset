# Visão geral dos filtros

Um filtro transforma parâmetros da URL em condições da ORM. Esta seção mostra como isso acontece e como escrever os seus.

## Três backends, um pipeline

`config/settings.py` já ativa os três para toda a API:

```python
'DEFAULT_FILTER_BACKENDS': [
    'django_filters.rest_framework.DjangoFilterBackend',
    'rest_framework.filters.SearchFilter',
    'rest_framework.filters.OrderingFilter',
],
```

Eles agem em sequência, cada um recebendo o queryset do anterior:

```mermaid
flowchart LR
    A["get_queryset()"] --> B["DjangoFilterBackend<br>?format=vinyl"]
    B --> C["SearchFilter<br>?search=live"]
    C --> D["OrderingFilter<br>?ordering=-price"]
    D --> E["Paginação<br>?page=2"]
```

| Backend | Ativado na view por | Parâmetro | Página |
|---|---|---|---|
| `DjangoFilterBackend` | `filterset_fields` ou `filterset_class` | Um por filtro | [django-filter](01-django-filter.md) |
| `SearchFilter` | `search_fields` | `search` | [Busca e ordenação](02-busca-e-ordenacao.md) |
| `OrderingFilter` | `ordering_fields` | `ordering` | [Busca e ordenação](02-busca-e-ordenacao.md#orderingfilter) |

**Sem o atributo correspondente**, os dois primeiros não fazem nada. O `OrderingFilter` é exceção: sem `ordering_fields`, aceita os campos legíveis do serializer. Por isso `?ordering=-price` já funciona no CRUD mínimo.

## Seu primeiro filtro

Em `lab/views.py`, acrescente uma linha:

```python
class AlbumViewSet(viewsets.ModelViewSet):
    queryset = Album.objects.all()
    serializer_class = serializers.AlbumSerializer
    filterset_fields = ["format", "artist"]
```

Teste em `/api/albums/?format=vinyl`. Os parâmetros se combinam com **E**: `?format=vinyl&artist=4`.

## Tudo junto

```jsonc
{
  "count": 2,
  "next": null,
  "previous": null,
  "results": [
    {
      "id": 5,
      "title": "Crown of Rivets",
      "artist": { "id": 2, "name": "Iron Meridian", "country": "Reino Unido" },
      "label": { "id": 2, "name": "Iron Anvil Music", "country": "Reino Unido" },
      "year": 1988,
      "release_date": "1988-10-17",
      "price": "59.90",
      "stock": 12,
      "in_stock": true,
      "format": "cd",
      "format_display": "CD",
      "average_rating": "3.75",
      "genres": [
        { "id": 2, "name": "Heavy Metal", "slug": "heavy-metal" },
        { "id": 3, "name": "Thrash Metal", "slug": "thrash-metal" }
      ],
      "tags": [
        { "id": 1, "name": "Clássico", "slug": "classico" },
        { "id": 6, "name": "Remasterizado", "slug": "remasterizado" }
      ],
      "review_count": 4,
      "units_sold": 4,
      "track_count": 5
    }
    // ... mais 1
  ]
}
```

| Parâmetro | Vira |
|---|---|
| `genre=rock` | `filter(genres__in=...).distinct()` |
| `price_max=60` | `filter(price__lte=60)` |
| `search=iron` | `filter(Q(title__icontains="iron") \| Q(artist__name__icontains="iron"))` |
| `ordering=-price` | `order_by("-price")` |

## Parâmetros desconhecidos são ignorados

`/api/albums/?preco=10` devolve **todos** os álbuns, sem erro. Se um filtro parece não funcionar, confira primeiro o nome do parâmetro. Já um **valor** inválido em um filtro conhecido devolve 400:

```http
GET /api/albums/?price_min=barato
```

Resposta `400`:

```jsonc
{
  "price_min": [ "Informe um número." ]
}
```

## Filtros no detalhe e nas `@action`

`get_object()` também passa por `filter_queryset`. Assim, `/api/albums/1/?format=cd` devolve 404 se o álbum 1 for um vinil.

Em uma ação sua, chame `self.filter_queryset(...)`. Sem isso, os filtros não valem. Para desligá-los em uma ação, use `@action(filter_backends=[])`.

## Cuidados

- **Não exponha tudo.** Cada filtro é uma promessa da API e uma consulta que alguém pode fazer em escala.
- **Relações "para muitos" repetem linhas.** Use [`distinct()`](../orm/01-querysets.md#linhas-repetidas-e-distinct) ou [`Exists`](../orm/05-subquery-e-exists.md#exists).
- **Teste os dois lados** de um booleano: `true` e `false`.

## Veja também

- [Referência dos filtros](03-referencia.md), com todos os parâmetros do gabarito
- [Desafio 2](../desafios.md#2-filtros-simples) e [desafio 3](../desafios.md#3-filtros-por-relacionamento)
- Oficial: [filtros no DRF](https://www.django-rest-framework.org/api-guide/filtering/), [integração do django-filter](https://django-filter.readthedocs.io/en/stable/guide/rest_framework.html)

---

[← Endpoints avançados](../drf/04-endpoints.md) · [Índice](../README.md) · [django-filter →](../filtros/01-django-filter.md)
