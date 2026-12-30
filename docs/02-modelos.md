# Models e relacionamentos

O domínio é um catálogo musical com loja. Esta página mostra como as tabelas se ligam e quais situações o banco populado oferece. O código está em [`lab/models.py`](../lab/models.py).

## Diagrama

```mermaid
erDiagram
    Label |o--o{ Artist : contrata
    Label |o--o{ Album : lanca
    Artist ||--o| ArtistProfile : tem
    Artist ||--o{ Album : grava
    Genre |o--o{ Genre : "parent"
    Album }o--o{ Genre : classificado
    Album }o--o{ Tag : marcado
    Album ||--o{ Track : contem
    Playlist ||--o{ PlaylistTrack : ordena
    Track ||--o{ PlaylistTrack : aparece
    Customer ||--o{ Order : faz
    Order ||--o{ OrderItem : contem
    Album ||--o{ OrderItem : vendido
    Album ||--o{ Review : recebe
    Customer ||--o{ Review : escreve
```

## Os quatro tipos de relação

| Tipo | Exemplo | Do lado que declara | Do lado oposto |
|---|---|---|---|
| Chave estrangeira | `Album.artist` | `album.artist` (objeto) | `artist.albums` (manager) |
| Um para um | `ArtistProfile.artist` | `profile.artist` | `artist.profile` (objeto ou exceção) |
| Muitos para muitos | `Album.genres` | `album.genres` (manager) | `genre.albums` (manager) |
| M:N com tabela própria | `Playlist.tracks` | `playlist.tracks` | `track.playlists` |

O nome do lado oposto vem de `related_name`. Sem ele, o Django usaria `album_set`. O mesmo nome vale nos filtros, com `__` para atravessar a relação:

```python
Artist.objects.get(name="Iron Meridian").albums.count()  # → 3
Artist.objects.filter(albums__format="vinyl").distinct().count()  # → 9
```

### O um para um pode não existir

Três artistas não têm perfil. Acessar o lado reverso lança exceção em vez de devolver `None`:

```python
artist = Artist.objects.get(name="Silent Debut")
artist.profile  # → RelatedObjectDoesNotExist: Artist has no profile.
hasattr(artist, "profile")  # → False
Artist.objects.filter(profile__isnull=True).count()  # → 3
```

### M:N com `through`

`PlaylistTrack` guarda dados **da ligação**: a posição e a data de inclusão. Para ler a playlist em ordem, percorra a tabela intermediária:

```python
playlist = Playlist.objects.get(name="Jazz para Chuva")
entries = playlist.entries.select_related("track").order_by("position")
[(e.position, e.track.title) for e in entries[:3]]
# → [(1, 'Noite Distante'), (2, 'Silver Echo'), (3, 'Paper Winter')]
```

Para gravar pela relação direta, informe os campos extras:

```python
playlist.tracks.add(Track.objects.first(), through_defaults={"position": 99})
```

### Auto-relacionamento

`Genre.parent` aponta para o próprio `Genre`, com até três níveis:

```python
thrash = Genre.objects.get(slug="thrash-metal")
[thrash.name, thrash.parent.name, thrash.parent.parent.name]
# → ['Thrash Metal', 'Heavy Metal', 'Rock']
[g.name for g in Genre.objects.get(slug="rock").children.all()]
# → ['Heavy Metal', 'Progressive', 'Punk']
```

O nome "Progressive" existe em dois ramos. Por isso os filtros da API usam o `slug`, que é único.

## O que acontece ao excluir

| Relação | `on_delete` | Efeito |
|---|---|---|
| `Artist.label`, `Album.label` | `SET_NULL` | O campo vira `NULL` |
| `Album.artist`, `Track.album`, `Review.album` | `CASCADE` | Os filhos são excluídos |
| `Genre.parent`, `Order.customer`, `OrderItem.album` | `PROTECT` | A exclusão é recusada com `ProtectedError` |

```python
Customer.objects.get(name="Ana Beatriz Lima").delete()
# → ProtectedError: ("Cannot delete some instances of model 'Customer' because they are referenced through protected foreign keys: 'Or...
```

As regras se combinam: excluir um artista excluiria seus álbuns em cascata, mas um álbum já vendido está protegido, então a operação inteira falha.

## Constraints

São regras garantidas pelo banco, qualquer que seja o caminho da escrita:

| Constraint | Regra |
|---|---|
| `track_unique_album_number` | Uma faixa por número em cada álbum |
| `album_unique_artist_title_format` | Mesmo título só se repete em outro formato |
| `playlisttrack_unique_playlist_track` | Uma faixa aparece uma vez por playlist |
| `orderitem_unique_order_album` | Um álbum aparece uma vez por pedido |
| `review_unique_album_customer` | Uma avaliação por cliente e álbum |
| `review_rating_range` | Nota de 1 a 5 |
| `album_price_gte_0`, `order_discount_gte_0` e outras | Valores não negativos |
| `genre_parent_not_self` | Um gênero não é pai de si mesmo |

`PlaylistTrack.position` **não** é única por playlist: no SQLite, um `update(position=F("position") + 1)` poderia esbarrar na própria constraint no meio da operação. Veja [Escrita e integridade](orm/09-escrita.md#constraints).

## Decisões que você vai notar

- **`created_at` usa `default=timezone.now`**, não `auto_now_add=True`, que ignoraria as datas históricas do seed.
- **`Album.average_rating` é um cache** da média das reviews. O CRUD mínimo não o atualiza: é o [desafio 8](desafios.md#8-nota-média-em-dia).
- **`OrderItem.unit_price` é uma cópia** do preço no momento da compra. O preço do álbum pode mudar depois.
- **`Order.coupon` e `Review.comment` aceitam `NULL`**, para praticar `isnull` e `Coalesce`. Em `comment` convivem `NULL` e texto vazio.

## Casos prontos para testar

| Situação | Consulta | Quantos |
|---|---|---|
| Artistas sem selo | `Artist.objects.filter(label=None)` | 4 |
| Artistas sem perfil | `Artist.objects.filter(profile=None)` | 3 |
| Artistas sem álbum | `Artist.objects.filter(albums=None)` | 1 |
| Selos sem artistas | `Label.objects.filter(artists=None)` | 1 |
| Álbuns esgotados | `Album.objects.filter(stock=0)` | 5 |
| Álbuns sem data | `Album.objects.filter(release_date=None)` | 3 |
| Álbuns sem reviews | `Album.objects.filter(reviews=None)` | 5 |
| Álbuns nunca pedidos | `Album.objects.filter(order_items=None)` | 3 |
| Playlists vazias | `Playlist.objects.filter(entries=None)` | 1 |
| Clientes sem pedidos | `Customer.objects.filter(orders=None)` | 4 |
| Pedidos sem cupom | `Order.objects.filter(coupon=None)` | 41 |
| Reviews com `comment` `NULL` | `Review.objects.filter(comment=None)` | 10 |
| Reviews com `comment` vazio | `Review.objects.filter(comment="")` | 3 |

## Veja também

- [QuerySets](orm/01-querysets.md) e [Relacionamentos e N+1](orm/03-relacionamentos.md)
- Oficial: [models](https://docs.djangoproject.com/en/6.1/topics/db/models/), [campos e `on_delete`](https://docs.djangoproject.com/en/6.1/ref/models/fields/#django.db.models.ForeignKey.on_delete), [constraints](https://docs.djangoproject.com/en/6.1/ref/models/constraints/)

---

[← Começando](01-comecando.md) · [Índice](README.md) · [QuerySets →](orm/01-querysets.md)
