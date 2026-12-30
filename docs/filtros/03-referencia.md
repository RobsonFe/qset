# Referência dos filtros

Todos os parâmetros do [`filters.py` do gabarito](../codigo/filters.py), com um exemplo de URL, a consulta equivalente e quantos registros ela encontra no banco original.

> Estes filtros só respondem na sua API depois que você os escrever ou [ativar o gabarito](../codigo/README.md).

Todos se combinam entre si e com [busca, ordenação](02-busca-e-ordenacao.md) e [paginação](../drf/03-rotas-e-paginacao.md#paginação).

## Selos

`LabelFilter` em `/api/labels/`

| URL | ORM | Registros |
|---|---|---|
| `?country=brasil` | `filter(country__iexact="brasil")` | 1 |
| `?is_active=false` | `filter(is_active=False)` | 1 |
| `?founded_year_min=2000` | `filter(founded_year__gte=2000)` | 2 |
| `?founded_year_max=1980` | `filter(founded_year__lte=1980)` | 2 |

## Gêneros

`GenreFilter` em `/api/genres/`

| URL | ORM | Registros |
|---|---|---|
| `?slug=rock` | `filter(slug="rock")` | 1 |
| `?is_root=true` | `filter(parent__isnull=True)` | 4 |
| `?parent=1` | `filter(parent=1)` | 3 |
| `?parent_slug=heavy-metal` | `filter(parent__slug="heavy-metal")` | 2 |

`is_root` lê diretamente o lookup `isnull`, então não precisa de inversão. Para a hierarquia inteira, veja a [árvore de gêneros](../drf/04-endpoints.md#árvore-de-gêneros).

## Tags

`TagFilter` em `/api/tags/`

| URL | ORM | Registros |
|---|---|---|
| `?slug=cult` | `filter(slug="cult")` | 1 |

```python
class TagFilter(filters.FilterSet):
    class Meta:
        model = Tag
        fields = ["slug"]
```

<sub>[`filters.py`, linhas 46-49](../codigo/filters.py#L46-L49)</sub>

O menor `FilterSet` possível. Equivale a `filterset_fields = ["slug"]` na view.

## Artistas

`ArtistFilter` em `/api/artists/`

| URL | ORM | Registros |
|---|---|---|
| `?country=brasil` | `filter(country__iexact="brasil")` | 4 |
| `?is_active=false` | `filter(is_active=False)` | 3 |
| `?label=1` | `filter(label=1)` | 3 |
| `?formed_year_min=2010` | `filter(formed_year__gte=2010)` | 3 |
| `?formed_year_max=1980` | `filter(formed_year__lte=1980)` | 4 |
| `?has_label=false` | `filter(label__isnull=True)` | 4 |
| `?has_profile=false` | `filter(profile__isnull=True)` | 3 |
| `?has_albums=false` | `filter(~Exists(Album.objects.filter(artist=OuterRef("pk"))))` | 1 |

```python
class ArtistFilter(filters.FilterSet):
    country = filters.CharFilter(lookup_expr="iexact")
    formed_year_min = filters.NumberFilter(field_name="formed_year", lookup_expr="gte")
    formed_year_max = filters.NumberFilter(field_name="formed_year", lookup_expr="lte")
    has_label = filters.BooleanFilter(field_name="label", lookup_expr="isnull", exclude=True)
    has_profile = filters.BooleanFilter(field_name="profile", lookup_expr="isnull", exclude=True)
    has_albums = filters.BooleanFilter(method="filter_has_albums")

    class Meta:
        model = Artist
        fields = ["country", "is_active", "label"]

    def filter_has_albums(self, queryset, name, value):
        return filter_exists(queryset, Album.objects.filter(artist=OuterRef("pk")), value)
```

<sub>[`filters.py`, linhas 52-65](../codigo/filters.py#L52-L65)</sub>

`has_label` e `has_profile` usam `exclude=True`; `has_albums` usa `Exists`, pois a relação é "para muitos". Veja [as duas técnicas](01-django-filter.md#tem-ou-não-tem-para-colunas-anuláveis). Artistas sem `formed_year` não aparecem em nenhum dos intervalos: [`NULL` não é comparável](../orm/02-q-e-f.md#null-não-é-igual-a-nada).

## Perfis de artistas

`ArtistProfileFilter` em `/api/artist-profiles/`

| URL | ORM | Registros |
|---|---|---|
| `?artist=1` | `filter(artist=1)` | 1 |
| `?members_min=5` | `filter(members_count__gte=5)` | 4 |
| `?members_max=2` | `filter(members_count__lte=2)` | 3 |
| `?city=santo` | `filter(metadata__origin_city__icontains="santo")` | 1 |
| `?has_website=false` | `filter(website="")` | 6 |

`city` procura [dentro do JSON](01-django-filter.md#dentro-de-json).

## Álbuns

`AlbumFilter` em `/api/albums/`

| URL | ORM | Registros |
|---|---|---|
| `?format=vinyl` | `filter(format="vinyl")` | 10 |
| `?artist=4` | `filter(artist=4)` | 3 |
| `?label=1` | `filter(label=1)` | 8 |
| `?price_min=200` | `filter(price__gte=200)` | 6 |
| `?price_max=30` | `filter(price__lte=30)` | 8 |
| `?year_min=2015` | `filter(year__gte=2015)` | 9 |
| `?year_max=1970` | `filter(year__lte=1970)` | 3 |
| `?rating_min=4.5` | `filter(average_rating__gte=4.5)` | 7 |
| `?tag=cult` | `filter(tags__slug="cult")` | 6 |
| `?genre=rock` | `filter(genres__in=Genre.objects.with_descendants("rock"))` | 18 |
| `?in_stock=false` | `filter(stock=0)` | 5 |
| `?has_reviews=false` | `filter(~Exists(Review.objects.filter(album=OuterRef("pk"))))` | 5 |

O código comentado está em [Filtros com `method`](01-django-filter.md#filtros-com-method). `genre=rock` também aplica `distinct()`; a contagem já o considera.

Os mesmos filtros valem para [`/stats/`](../drf/04-endpoints.md#estatísticas-de-álbuns) e [`/ranking/`](../drf/04-endpoints.md#ranking-por-formato).

## Faixas

`TrackFilter` em `/api/tracks/`

| URL | ORM | Registros |
|---|---|---|
| `?album=1` | `filter(album=1)` | 5 |
| `?artist=2` | `filter(album__artist=2)` | 17 |
| `?is_explicit=true` | `filter(is_explicit=True)` | 30 |
| `?duration_min=600` | `filter(duration_seconds__gte=600)` | 15 |
| `?duration_max=120` | `filter(duration_seconds__lte=120)` | 4 |
| `?plays_min=10000` | `filter(plays_count__gte=10000)` | 8 |

`artist` atravessa o álbum: `field_name="album__artist"`.

## Playlists

`PlaylistFilter` em `/api/playlists/`

| URL | ORM | Registros |
|---|---|---|
| `?is_empty=true` | `filter(~Exists(PlaylistTrack.objects.filter(playlist=OuterRef("pk"))))` | 1 |

## Faixas das playlists

`PlaylistTrackFilter` em `/api/playlist-tracks/`

| URL | ORM | Registros |
|---|---|---|
| `?playlist=2` | `filter(playlist=2)` | 8 |
| `?track=40` | `filter(track=40)` | 2 |

## Clientes

`CustomerFilter` em `/api/customers/`

| URL | ORM | Registros |
|---|---|---|
| `?city=paulo` | `filter(city__icontains="paulo")` | 4 |
| `?country=portugal` | `filter(country__iexact="portugal")` | 2 |
| `?is_vip=true` | `filter(is_vip=True)` | 5 |
| `?registered_after=2025-01-01` | `filter(registered_at__date__gte="2025-01-01")` | 6 |
| `?registered_before=2024-06-30` | `filter(registered_at__date__lte="2024-06-30")` | 6 |
| `?has_orders=false` | `filter(~Exists(Order.objects.filter(customer=OuterRef("pk"))))` | 4 |

## Pedidos

`OrderFilter` em `/api/orders/`

| URL | ORM | Registros |
|---|---|---|
| `?customer=1` | `filter(customer=1)` | 2 |
| `?status=paid&status=shipped` | `filter(status__in=["paid", "shipped"])` | 43 |
| `?created_after=2026-06-01` | `filter(created_at__date__gte="2026-06-01")` | 19 |
| `?created_before=2025-08-31` | `filter(created_at__date__lte="2025-08-31")` | 10 |
| `?has_coupon=true` | `filter(coupon__isnull=False)` | 19 |

Detalhes em [Data de um `DateTimeField`](01-django-filter.md#data-de-um-datetimefield) e [Vários valores](01-django-filter.md#vários-valores). Valem também para o [resumo mensal](../drf/04-endpoints.md#resumo-mensal-de-pedidos).

## Itens de pedidos

`OrderItemFilter` em `/api/order-items/`

| URL | ORM | Registros |
|---|---|---|
| `?order=1` | `filter(order=1)` | 4 |
| `?album=28` | `filter(album=28)` | 10 |
| `?status=canceled` | `filter(order__status="canceled")` | 14 |

`status` pertence ao pedido, e aqui aceita um só valor (`ChoiceFilter`).

## Reviews

`ReviewFilter` em `/api/reviews/`

| URL | ORM | Registros |
|---|---|---|
| `?album=28` | `filter(album=28)` | 5 |
| `?customer=1` | `filter(customer=1)` | 1 |
| `?rating=5` | `filter(rating=5)` | 32 |
| `?rating_min=4` | `filter(rating__gte=4)` | 48 |
| `?rating_max=2` | `filter(rating__lte=2)` | 12 |
| `?has_comment=false` | `filter(Q(comment__isnull=True) \| Q(comment=""))` | 13 |

`has_comment` trata `NULL` e texto vazio [como a mesma coisa](../orm/02-q-e-f.md#q-no-gabarito).

## Combinações para experimentar

| URL | ORM | Registros |
|---|---|---|
| `?genre=rock&price_max=100&in_stock=true&ordering=-units_sold` | `filter(genres__in=Genre.objects.with_descendants("rock"), price__lte=100, stock__gt=0)` | 9 |

| URL | ORM | Registros |
|---|---|---|
| `?created_after=2026-01-01&created_before=2026-06-30&has_coupon=true` | `filter(created_at__date__gte="2026-01-01", created_at__date__lte="2026-06-30", coupon__isnull=False)` | 6 |

| URL | ORM | Registros |
|---|---|---|
| `?has_comment=false&rating_min=4` | `filter(Q(comment__isnull=True) \| Q(comment=""), rating__gte=4)` | 9 |

## Veja também

- [Lookups da ORM](../orm/01-querysets.md#lookups)
- [Desafio 2](../desafios.md#2-filtros-simples) e [desafio 3](../desafios.md#3-filtros-por-relacionamento)
- Oficial: [tipos de filtro](https://django-filter.readthedocs.io/en/stable/ref/filters.html)

---

[← Busca e ordenação](../filtros/02-busca-e-ordenacao.md) · [Índice](../README.md) · [Ferramentas →](../ferramentas.md)
