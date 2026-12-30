# Busca e ordenação

Dois backends do próprio DRF, configurados com uma lista cada.

## `SearchFilter`

```python
search_fields = ["title", "artist__name"]
```

`?search=iron` procura o termo em **qualquer** dos campos, com `icontains`. Com mais de uma palavra, **todas** precisam aparecer, cada uma em qualquer campo. Este é o SQL de `?search=iron steel`:

```sql
SELECT lab_album.title AS title
FROM lab_album
INNER JOIN lab_artist ON (lab_album.artist_id = lab_artist.id)
WHERE ((lab_album.title LIKE '%iron%' ESCAPE '\' OR lab_artist.name LIKE '%iron%' ESCAPE '\') AND (lab_album.title LIKE '%steel%' ESCAPE '\' OR lab_artist.name LIKE '%steel%' ESCAPE '\'))
ORDER BY 1 ASC, lab_album.id ASC
```

A ordem das palavras não importa. Aspas mantêm a frase inteira: `?search="steel horizon"`.

### Prefixos

Mudam o tipo de comparação de cada campo:

| Prefixo | Lookup | Exemplo |
|---|---|---|
| (nenhum) | `icontains` | `"title"` |
| `^` | `istartswith` | `"^title"` |
| `=` | `iexact` | `"=email"` |
| `$` | `iregex` | `"$title"` |
| `@` | `search` | Só no PostgreSQL |

### Quando a busca deixa de bastar

`icontains` percorre a tabela inteira, não ordena por relevância e diferencia acentos. No SQLite, letras acentuadas maiúsculas e minúsculas também não se equivalem. Para mais que isso, use a busca textual do PostgreSQL ou uma ferramenta dedicada.

## `OrderingFilter`

```python
ordering_fields = ["title", "price", "units_sold"]
ordering = ["title"]          # opcional: o padrão
```

| URL | ORM |
|---|---|
| `?ordering=price` | `order_by("price")` |
| `?ordering=-price` | `order_by("-price")` |
| `?ordering=format,-price` | `order_by("format", "-price")` |

- **Campos fora da lista são ignorados**, sem erro.
- **Sem `ordering_fields`**, valem os campos legíveis do serializer. Defina a lista para controlar o que é exposto.
- **`"__all__"`** libera todos os campos do model.

### Ordenar por annotations

`units_sold`, `total_spent` e `album_count` não são colunas, mas funcionam, porque são [annotations](../orm/08-managers.md) do queryset da view:

```jsonc
{
  "count": 20,
  "next": "http://127.0.0.1:8000/api/customers/?ordering=-total_spent&page=2&page_size=2",
  "previous": null,
  "results": [
    {
      "id": 10,
      "name": "João Pimentel",
      "email": "joao.pimentel@example.com",
      "city": "Porto",
      "country": "Portugal",
      "registered_at": "2024-03-03T09:00:00-03:00",
      "is_vip": false,
      "order_count": 6,
      "total_spent": "1871.12"
    },
    {
      "id": 1,
      "name": "Ana Beatriz Lima",
      "email": "ana.lima@example.com",
      "city": "São Paulo",
      "country": "Brasil",
      "registered_at": "2025-04-06T09:00:00-03:00",
      "is_vip": true,
      "order_count": 2,
      "total_spent": "1673.60"
    }
  ]
}
```

### Empates e paginação

`?ordering=-year` deixa vários álbuns empatados, e o banco pode devolvê-los em ordem diferente a cada página. O cliente pode desempatar com `?ordering=-year,title`, se `title` for permitido. Para garantir sempre, estenda o backend:

```python
class StableOrderingFilter(OrderingFilter):
    def get_ordering(self, request, queryset, view):
        ordering = super().get_ordering(request, queryset, view)
        return [*ordering, "pk"] if ordering else ordering
```

## No gabarito

| Recurso | `search_fields` | `ordering_fields` |
|---|---|---|
| `labels` | `name`, `country` | `name`, `founded_year`, `artist_count`, `album_count` |
| `genres` | `name`, `slug` | `name`, `album_count` |
| `tags` | `name`, `slug` | `name`, `album_count` |
| `artists` | `name`, `country`, `profile__bio` | `name`, `formed_year`, `album_count` |
| `artist-profiles` | `artist__name`, `bio` | `artist__name`, `members_count` |
| `albums` | `title`, `artist__name` | `title`, `year`, `release_date`, `price`, `stock`, `average_rating`, `units_sold`, `review_count` |
| `tracks` | `title`, `album__title`, `album__artist__name` | `track_number`, `title`, `duration_seconds`, `plays_count` |
| `playlists` | `name`, `description` | `name`, `created_at` |
| `playlist-tracks` | `playlist__name`, `track__title` | `position`, `added_at` |
| `customers` | `name`, `email`, `city` | `name`, `registered_at`, `order_count`, `total_spent` |
| `orders` | `customer__name`, `customer__email`, `coupon` | `created_at`, `total`, `item_count` |
| `order-items` | `album__title`, `order__customer__name` | `quantity`, `unit_price`, `order__created_at` |
| `reviews` | `comment`, `album__title`, `customer__name` | `rating`, `created_at` |

## Experimente

1. Faça a busca de clientes por e-mail exigir correspondência exata.
2. Ordene os álbuns por nota com os sem avaliação no fim. Dica: [`nulls_last`](../orm/01-querysets.md#ordenar-e-fatiar) dentro de um backend próprio.

## Veja também

- [Visão geral dos filtros](README.md)
- [Desafio 2](../desafios.md#2-filtros-simples)
- Oficial: [`SearchFilter`](https://www.django-rest-framework.org/api-guide/filtering/#searchfilter), [`OrderingFilter`](https://www.django-rest-framework.org/api-guide/filtering/#orderingfilter)

---

[← django-filter](../filtros/01-django-filter.md) · [Índice](../README.md) · [Referência dos filtros →](../filtros/03-referencia.md)
