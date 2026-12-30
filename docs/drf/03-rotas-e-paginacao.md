# Rotas e paginação

Como a URL chega ao método certo do ViewSet, e como listas grandes são divididas.

## Do projeto ao app

`config/urls.py` delega tudo o que começa com `/api/`:

```python
urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/', include('lab.urls')),
]
```

## `DefaultRouter`

O router gera as URLs a partir dos ViewSets registrados:

```python
router = DefaultRouter()
router.register("albums", views.AlbumViewSet)

urlpatterns = router.urls
```

Esse registro cria:

| URL | `GET` | `POST` | `PUT` | `PATCH` | `DELETE` | Nome |
|---|---|---|---|---|---|---|
| `albums/` | `list` | `create` | | | | `album-list` |
| `albums/{pk}/` | `retrieve` | | `update` | `partial_update` | `destroy` | `album-detail` |

E ainda a página inicial `/api/`, com o índice, e variantes com sufixo, como `/api/albums.json`. O `SimpleRouter` faz o mesmo, sem esses dois extras.

### `basename`

É o prefixo dos nomes de rota. Por padrão, sai do model do `queryset`: `ArtistProfile` vira `artistprofile`. É **obrigatório** informá-lo quando a view não tem o atributo `queryset`, só `get_queryset()`. O gabarito sempre o informa:

```python
router = DefaultRouter()
```

<sub>[`urls.py`, linha 5](../codigo/urls.py#L5-L5)</sub>

```python
router.register("artist-profiles", views.ArtistProfileViewSet, basename="artist-profile")
```

Com o nome, você monta URLs sem escrevê-las à mão:

```python
reverse("album-detail", args=[1])  # → '/api/albums/1/'
reverse("order-monthly-summary")  # → '/api/orders/monthly-summary/'
```

O arquivo completo é [`docs/codigo/urls.py`](../codigo/urls.py). Para listar as rotas reais: `poetry run python manage.py show_urls`.

## `@action`: rotas extras

| Declaração | URL | Nome |
|---|---|---|
| `@action(detail=False)` em `stats` | `/api/albums/stats/` | `album-stats` |
| `@action(detail=True)` em `full` | `/api/albums/{pk}/full/` | `album-full` |
| `@action(detail=False, url_path="top-per-album")` | `/api/tracks/top-per-album/` | `track-top-per-album` |
| `@action(detail=True, methods=["post"])` em `restock` | `/api/albums/{pk}/restock/` | `album-restock` |

- **`detail`** diz se a ação é sobre um objeto (recebe `pk`) ou sobre a coleção.
- **`methods`** é `["get"]` por padrão.
- **`url_path`** muda a URL. Sem ele, vale o nome do método.
- Outros argumentos **sobrescrevem atributos da view** só naquela ação:

```python
@action(detail=False, pagination_class=None, filter_backends=[])
def tree(self, request):
```

A árvore de gêneros precisa de todos os registros, por isso dispensa paginação e filtros.

O router coloca as rotas extras de coleção antes de `{pk}/`. Assim, `/albums/stats/` não é confundida com um álbum de `pk="stats"`.

## Paginação

Configurada para todo o projeto em `settings.py`, com esta classe de [`lab/pagination.py`](../../lab/pagination.py):

```python
class DefaultPagination(PageNumberPagination):
    page_size = 20
    page_size_query_param = "page_size"
    max_page_size = 100
```

| Atributo | Efeito |
|---|---|
| `page_size` | Itens por página |
| `page_size_query_param` | Permite `?page_size=5`; sem ele, o cliente não escolhe |
| `max_page_size` | Teto, para ninguém pedir tudo de uma vez |

```jsonc
{
  "count": 10,
  "next": "http://127.0.0.1:8000/api/tags/?page=3&page_size=3",
  "previous": "http://127.0.0.1:8000/api/tags/?page_size=3",
  "results": [
    { "id": 9, "name": "Cult", "slug": "cult", "album_count": 6 }
    // ... mais 2
  ]
}
```

São duas queries: `SELECT COUNT(*)` e a página com `LIMIT/OFFSET`. Uma página inexistente devolve 404.

### Em uma `@action`

Nada é automático dentro de uma ação sua. O padrão é:

```python
page = self.paginate_queryset(queryset)
data = MeuSerializer(page, many=True).data
return self.get_paginated_response(data)
```

`get_paginated_response` devolve um `Response`, e você pode acrescentar chaves a `response.data`. O [endpoint de estatísticas](04-endpoints.md#estatísticas-de-álbuns) inclui `summary` assim.

### Outros estilos

| Classe | URL | Quando |
|---|---|---|
| `PageNumberPagination` | `?page=2` | Listas com número de página |
| `LimitOffsetPagination` | `?limit=20&offset=40` | O cliente controla a janela |
| `CursorPagination` | `?cursor=...` | Tabelas grandes e rolagem infinita: sem `COUNT` e sem pular linhas |

Toda paginação precisa de uma ordenação estável. Veja [Ordenar e fatiar](../orm/01-querysets.md#ordenar-e-fatiar).

## `?format=` é especial

O DRF reserva esse parâmetro para escolher o formato da resposta (`?format=json`). Como `Album` tem um campo `format`, `?format=vinyl` devolveria 404. Por isso `settings.py` desliga o recurso:

```python
'URL_FORMAT_OVERRIDE': None,
```

O sufixo na URL (`/api/albums.json`) e o cabeçalho `Accept` continuam funcionando.

## Experimente

1. Dê às faixas uma paginação própria, de 50 itens, com `pagination_class` na view.
2. Crie `GET /api/artists/{id}/albums/` com `@action`.
3. Troque a paginação de pedidos por cursor e observe as queries.

## Veja também

- [ViewSets](02-viewsets.md) e [Endpoints avançados](04-endpoints.md)
- [`show_urls`](../ferramentas.md#show_urls)
- Oficial: [routers](https://www.django-rest-framework.org/api-guide/routers/), [ações extras](https://www.django-rest-framework.org/api-guide/viewsets/#marking-extra-actions-for-routing), [paginação](https://www.django-rest-framework.org/api-guide/pagination/)

---

[← ViewSets](../drf/02-viewsets.md) · [Índice](../README.md) · [Endpoints avançados →](../drf/04-endpoints.md)
