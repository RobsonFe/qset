# Relacionamentos e N+1

O erro de performance mais comum com ORMs é buscar uma lista e depois fazer uma query por item. Aqui você aprende a reconhecê-lo e a corrigi-lo.

## O problema

```python
from django.db import connection
from django.test.utils import CaptureQueriesContext

with CaptureQueriesContext(connection) as queries:
    names = [album.artist.name for album in Album.objects.all()]

len(queries)  # → 31
```

Uma query busca os 30 álbuns e cada `album.artist` faz mais uma: **N+1**. O código parece inocente, e com poucos registros ninguém nota.

No CRUD mínimo a causa são os campos `genres` e `tags`, que o `fields = "__all__"` serializa. São duas queries por álbum, mais a listagem e a contagem: 42 para uma página de 20.

## `select_related`: JOIN

Para relações com **um** objeto do outro lado (`ForeignKey`, `OneToOneField` e o reverso do um para um):

```python
with CaptureQueriesContext(connection) as queries:
    names = [album.artist.name for album in Album.objects.select_related("artist")]

len(queries)  # → 1
```

```sql
SELECT lab_album.*, lab_artist.*
FROM lab_album
INNER JOIN lab_artist ON (lab_album.artist_id = lab_artist.id)
ORDER BY lab_album.id ASC
LIMIT 20
```

Vários níveis de uma vez, com `__`:

```python
track = Track.objects.select_related("album__artist", "album__label").first()
track.album.artist.name  # → 'Cinza Vulcânica'
```

Se a chave aceita `NULL`, o Django usa `LEFT OUTER JOIN` e mantém as linhas sem relação.

## `prefetch_related`: segunda query

Para relações com **muitos** objetos (`ManyToMany` e o reverso da `ForeignKey`). Um `JOIN` repetiria cada álbum por gênero, então o Django faz uma query extra por relação e junta em Python:

```python
with CaptureQueriesContext(connection) as queries:
    data = [(a.title, [g.name for g in a.genres.all()]) for a in Album.objects.prefetch_related("genres")]

len(queries)  # → 2
```

```sql
SELECT lab_album.*
FROM lab_album
WHERE lab_album.id IN (1, 2, 3)
ORDER BY lab_album.id ASC;

SELECT (lab_album_genres.album_id) AS _prefetch_related_val_album_id, lab_genre.*
FROM lab_genre
INNER JOIN lab_album_genres ON (lab_genre.id = lab_album_genres.genre_id)
WHERE lab_album_genres.album_id IN (1, 2, 3)
ORDER BY lab_genre.name ASC, lab_genre.slug ASC
```

O número de queries passa a ser fixo, qualquer que seja o tamanho da lista.

### Como escolher

| Relação | Use | Custo |
|---|---|---|
| `ForeignKey`, `OneToOne` | `select_related` | `JOIN` na mesma query |
| Reverso de `ForeignKey`, `ManyToMany` | `prefetch_related` | +1 query por relação |
| FK do outro lado de um prefetch | [`Prefetch`](#prefetch-controlar-a-segunda-query) com `select_related` | Nenhuma query a mais |

No gabarito, a listagem de álbuns combina os dois:

```python
def with_relations(self):
    return self.select_related("artist", "label").prefetch_related("genres", "tags")
```

<sub>[`querysets.py`, linhas 45-46](../codigo/querysets.py#L45-L46)</sub>

**Retorno:** o mesmo QuerySet de álbuns, com `artist` e `label` no `JOIN` e `genres` e `tags` em duas queries extras.

## O prefetch só vale para `.all()`

Qualquer método que mude a consulta ignora o cache e volta ao banco:

```python
albums = list(Album.objects.prefetch_related("genres"))

with CaptureQueriesContext(connection) as queries:
    for album in albums:
        list(album.genres.all())                       # cache
        len(album.genres.all())                        # cache
        list(album.genres.filter(slug="rock"))         # query!
        album.genres.order_by("name").first()          # query!

len(queries)  # → 60
```

São duas por álbum. Filtre em Python sobre `.all()` ou use `Prefetch`.

## `Prefetch`: controlar a segunda query

`Prefetch` aceita um QuerySet próprio, com filtro, ordem e `select_related`:

```python
good = Prefetch(
    "reviews",
    queryset=Review.objects.filter(rating__gte=4).select_related("customer").order_by("-rating", "id"),
    to_attr="good_reviews",
)
album = Album.objects.prefetch_related(good).get(title="Windfall")
[(r.customer.name, r.rating) for r in album.good_reviews]
# → [('Eduarda Martins', 5), ('Noah Keller', 4)]
```

- **`queryset`** define o que é buscado.
- **`to_attr`** guarda uma **lista** em outro atributo. Use-o ao filtrar: sem ele, `album.reviews.all()` devolveria só parte das reviews, e quem lesse o código depois não saberia.

### No gabarito

O detalhe completo do álbum acrescenta faixas ordenadas e reviews com o nome do cliente:

```python
def get_queryset(self):
    queryset = super().get_queryset()
    if self.action == "full":
        queryset = queryset.prefetch_related(
            Prefetch("tracks", queryset=Track.objects.order_by("track_number")),
            Prefetch(
                "reviews",
                queryset=Review.objects.select_related("customer").order_by("-created_at"),
            ),
        )
    return queryset
```

<sub>[`views.py`, linhas 180-190](../codigo/views.py#L180-L190)</sub>

As playlists precisam da ordem da tabela intermediária e de três níveis de relação:

```python
class PlaylistViewSet(ReadWriteViewSet):
    queryset = Playlist.objects.prefetch_related(
        Prefetch(
            "entries",
            queryset=PlaylistTrack.objects.select_related("track__album__artist").order_by(
                "position", "id"
            ),
        )
    )
    serializer_class = serializers.PlaylistSerializer
    write_serializer_class = serializers.PlaylistWriteSerializer
    filterset_class = filters.PlaylistFilter
    search_fields = ["name", "description"]
    ordering_fields = ["name", "created_at"]
```

<sub>[`views.py`, linhas 293-306](../codigo/views.py#L293-L306)</sub>

Quem percorre `entries` tem acesso a `entry.track.album.artist` sem nenhuma query extra.

### Com fatias

É possível fatiar o QuerySet de um `Prefetch`. O Django usa uma [window function](07-window.md) para aplicar o limite por objeto:

```python
top = Prefetch("tracks", queryset=Track.objects.order_by("-plays_count")[:2], to_attr="top_tracks")
albums = Album.objects.prefetch_related(top).order_by("id")
[len(a.top_tracks) for a in albums[:5]]  # → [2, 2, 2, 2, 2]
```

## Auto-relacionamento

A árvore de gêneros tem três níveis. Percorrê-la com `genre.children.all()` faria uma query por nó. O gabarito busca tudo de uma vez e monta a árvore em Python:

```python
@action(detail=False, pagination_class=None, filter_backends=[])
def tree(self, request):
    """Hierarquia completa com uma única query, montada em Python."""
    rows = list(Genre.objects.order_by("name", "slug").values("id", "name", "slug", "parent_id"))
    nodes = {row["id"]: {**row, "children": []} for row in rows}
    roots = []
    for row in rows:
        node = nodes[row["id"]]
        parent_id = node.pop("parent_id")
        (nodes[parent_id]["children"] if parent_id else roots).append(node)
    return Response(roots)
```

<sub>[`views.py`, linhas 128-138](../codigo/views.py#L128-L138)</sub>

1. `values(...)` traz todas as linhas em uma query.
2. `nodes` indexa cada gênero pelo `id`, já com uma lista `children` vazia.
3. O laço pendura cada nó na lista do pai; quem não tem pai é raiz.

Como os dicionários são compartilhados por referência, a ordem de visita não importa. O resultado está em [Endpoints avançados](../drf/04-endpoints.md#árvore-de-gêneros).

## Teste para não regredir

`assertNumQueries` fixa um número. Para listagens, é melhor garantir que o número **não cresce**:

```python
# 1
class NPlusOneTests(ChallengeTestCase):
    def test_query_count_does_not_grow_with_page_size(self):
        for resource in RESOURCES:
            with self.subTest(resource):
                with CaptureQueriesContext(connection) as small:
                    self.get(f"{resource}/", page_size=2)
                with CaptureQueriesContext(connection) as large:
                    self.get(f"{resource}/", page_size=50)
                self.assertEqual(len(small), len(large))
```

<sub>[`test_desafios.py`, linhas 58-67](../codigo/test_desafios.py#L58-L67)</sub>

## Armadilhas

- **Serializers causam N+1 escondido.** Todo campo aninhado ou com `source="a.b"` precisa de prefetch na view. Veja [Serializers](../drf/01-serializers.md#serializers-não-devem-fazer-queries).
- **`select_related()` sem argumentos** segue apenas FKs não nulas e traz colunas demais. Diga o que você quer.
- **`count()`** em uma relação já carregada: `len(a.genres.all())` usa o cache. `a.genres.count()` também o aproveita quando há prefetch, mas sem prefetch vira uma query por item. Se só precisa do número, [anote](04-agregacao.md).

## Experimente

1. Faça `/api/playlists/` usar um número fixo de queries.
2. Descubra quantas queries custa listar pedidos com cliente, itens e título dos álbuns, antes e depois.
3. Troque `select_related("artist")` por `prefetch_related("artist")` e compare o SQL.

## Veja também

- [Desafio 1](../desafios.md#1-elimine-o-n1) e [desafio 10](../desafios.md#10-álbum-completo)
- [Contar queries](../ferramentas.md#contar-queries)
- Oficial: [`select_related`](https://docs.djangoproject.com/en/6.1/ref/models/querysets/#select-related), [`prefetch_related`](https://docs.djangoproject.com/en/6.1/ref/models/querysets/#prefetch-related), [otimização](https://docs.djangoproject.com/en/6.1/topics/db/optimization/)

---

[← Q e F](../orm/02-q-e-f.md) · [Índice](../README.md) · [Agregação →](../orm/04-agregacao.md)
