# Serializers

Um serializer faz duas traduções: de objetos para JSON, na leitura, e de JSON para dados validados, na escrita. As duas têm necessidades diferentes, e daí nasce a estrutura do gabarito.

> Os trechos vêm de [`docs/codigo/serializers.py`](../codigo/serializers.py). No projeto, `lab/serializers.py` tem só o mínimo, para você evoluir.

## O ponto de partida

```python
class AlbumSerializer(serializers.ModelSerializer):
    class Meta:
        model = Album
        fields = "__all__"
```

O `ModelSerializer` cria um campo para cada coluna e copia as regras do model: obrigatoriedade, tamanho, `choices`, `unique` e `UniqueConstraint`. Veja o que ele gerou:

```python
from rest_framework import serializers

class AlbumSerializer(serializers.ModelSerializer):
    class Meta:
        model = Album
        fields = "__all__"

print(repr(AlbumSerializer()))
```

```text
AlbumSerializer():
    id = BigIntegerField(label='ID', read_only=True)
    title = CharField(label='Título', max_length=160, required=True)
    year = IntegerField(label='Ano', max_value=9223372036854775807, min_value=0)
    release_date = DateField(allow_null=True, label='Data de lançamento', required=False)
    price = DecimalField(decimal_places=2, label='Preço', max_digits=8)
    stock = IntegerField(label='Estoque', max_value=9223372036854775807, min_value=0, required=False)
    format = ChoiceField(choices=[('vinyl', 'Vinil'), ('cd', 'CD'), ('digital', 'Digital')], label='Formato', required=True)
    average_rating = DecimalField(allow_null=True, decimal_places=2, label='Nota média', max_digits=3, required=False)
    artist = PrimaryKeyRelatedField(label='Artista', queryset=Artist.objects.all(), required=True)
    label = PrimaryKeyRelatedField(allow_null=True, label='Selo', queryset=Label.objects.all(), required=False)
    genres = PrimaryKeyRelatedField(label='Gêneros', many=True, queryset=Genre.objects.all(), required=False)
    tags = PrimaryKeyRelatedField(many=True, queryset=Tag.objects.all(), required=False)
    class Meta:
        validators = [<UniqueTogetherValidator(queryset=Album.objects.all(), fields=('artist', 'title', 'format'))>]
```

`"__all__"` é prático para começar, mas todo campo novo do model passa a ser público na API sem ninguém decidir isso. Prefira listar os campos.

### O ciclo de vida

| Etapa | Leitura | Escrita |
|---|---|---|
| Criar | `Serializer(obj)` ou `Serializer(qs, many=True)` | `Serializer(data=request.data)` |
| Validar | — | `is_valid(raise_exception=True)` |
| Resultado | `.data` | `.validated_data`, depois `.save()` |

`save()` chama `create()`, ou `update()` se você passou uma instância. Com `raise_exception=True`, erros viram uma resposta 400.

## Leitura e escrita separadas

Ao ler um álbum, queremos o nome do artista. Ao gravar, basta o ID. Duas classes resolvem melhor do que uma cheia de exceções.

**Leitura**, com objetos aninhados:

```python
class AlbumSerializer(serializers.ModelSerializer):
    artist = ArtistSummarySerializer(read_only=True)
    label = LabelSummarySerializer(read_only=True)
    genres = GenreSummarySerializer(many=True, read_only=True)
    tags = TagSummarySerializer(many=True, read_only=True)
    format_display = serializers.CharField(source="get_format_display", read_only=True)
    in_stock = serializers.SerializerMethodField()
    review_count = serializers.IntegerField(read_only=True)
    units_sold = serializers.IntegerField(read_only=True)
    track_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = Album
        fields = [
            "id", "title", "artist", "label", "year", "release_date", "price", "stock",
            "in_stock", "format", "format_display", "average_rating", "genres", "tags",
            "review_count", "units_sold", "track_count",
        ]

    def get_in_stock(self, obj):
        return obj.stock > 0
```

<sub>[`serializers.py`, linhas 177-197](../codigo/serializers.py#L177-L197)</sub>

**Escrita**, com chaves primárias:

```python
class AlbumWriteSerializer(serializers.ModelSerializer):
    class Meta:
        model = Album
        fields = [
            "id", "title", "artist", "label", "year", "release_date", "price", "stock",
            "format", "genres", "tags",
        ]
        extra_kwargs = {"price": {"min_value": Decimal("0")}}
```

<sub>[`serializers.py`, linhas 208-215](../codigo/serializers.py#L208-L215)</sub>

Na prática, você envia IDs e recebe o objeto completo:

```http
POST /api/albums/
Content-Type: application/json

{
  "title": "Primeiro",
  "artist": 15,
  "year": 2026,
  "price": "30.00",
  "format": "cd",
  "genres": [
    1
  ]
}
```

Resposta `201`:

```jsonc
{
  "id": 31,
  "title": "Primeiro",
  "artist": { "id": 15, "name": "Silent Debut", "country": "Portugal" },
  "label": null,
  "year": 2026,
  "release_date": null,
  "price": "30.00",
  "stock": 0,
  "in_stock": false,
  "format": "cd",
  "format_display": "CD",
  "average_rating": null,
  "genres": [
    { "id": 1, "name": "Rock", "slug": "rock" }
  ],
  "tags": [],
  "review_count": 0,
  "units_sold": 0,
  "track_count": 0
}
```

Quem escolhe a classe em cada ação é o [`ReadWriteViewSet`](02-viewsets.md#readwriteviewset). O mesmo par existe para `Artist`, `Playlist` e `Order`.

## Tipos de campo usados

### Aninhado

`ArtistSummarySerializer(read_only=True)` inclui um resumo do objeto relacionado. Use `many=True` para listas:

```python
class ArtistSummarySerializer(serializers.ModelSerializer):
    class Meta:
        model = Artist
        fields = ["id", "name", "country"]
```

<sub>[`serializers.py`, linhas 47-50](../codigo/serializers.py#L47-L50)</sub>

Um resumo separado evita ciclos (artista → álbuns → artista) e mantém a resposta pequena. Serializers aninhados são **somente leitura** por padrão: para gravar é preciso escrever `create()`, como em [`OrderWriteSerializer`](#orderwriteserializer-escrita-aninhada).

Quando o relacionado não existe, o valor é `null`. Vale também para o perfil de artista, cujo acesso em Python lançaria exceção: o DRF a trata.

```python
class ArtistSerializer(serializers.ModelSerializer):
    label = LabelSummarySerializer(read_only=True)
    profile = NestedArtistProfileSerializer(read_only=True)  # None se não houver
    album_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = Artist
        fields = [
            "id", "name", "country", "formed_year", "is_active", "label", "profile", "album_count",
        ]
```

<sub>[`serializers.py`, linhas 125-134](../codigo/serializers.py#L125-L134)</sub>

### `source`: buscar em outro lugar

```python
class PlaylistEntrySerializer(serializers.ModelSerializer):
    track_id = serializers.IntegerField(read_only=True)
    title = serializers.CharField(source="track.title", read_only=True)
    artist = serializers.CharField(source="track.album.artist.name", read_only=True)
    album = serializers.CharField(source="track.album.title", read_only=True)
    duration_seconds = serializers.IntegerField(source="track.duration_seconds", read_only=True)

    class Meta:
        model = PlaylistTrack
        fields = ["position", "track_id", "title", "artist", "album", "duration_seconds", "added_at"]
```

<sub>[`serializers.py`, linhas 258-267](../codigo/serializers.py#L258-L267)</sub>

`source="track.album.artist.name"` navega pelas relações. `source="get_format_display"` chama o método que o Django cria para campos com `choices`. Se algum elo do caminho puder ser nulo, informe `default=None`, como em `parent_name`:

```python
class GenreSerializer(serializers.ModelSerializer):
    parent_name = serializers.CharField(source="parent.name", read_only=True, default=None)
    album_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = Genre
        fields = ["id", "name", "slug", "parent", "parent_name", "album_count"]

    def validate_parent(self, parent):
        # Impede ciclos (A -> B -> A), que a constraint do banco não detecta.
        node = parent
        while node is not None and self.instance is not None:
            if node.pk == self.instance.pk:
                raise serializers.ValidationError("Um gênero não pode descender de si mesmo.")
            node = node.parent
        return parent
```

<sub>[`serializers.py`, linhas 85-100](../codigo/serializers.py#L85-L100)</sub>

### Annotations

Um campo comum com `read_only=True` lê um atributo criado por [`annotate`](../orm/04-agregacao.md):

```python
class LabelSerializer(serializers.ModelSerializer):
    artist_count = serializers.IntegerField(read_only=True)
    album_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = Label
        fields = [
            "id", "name", "country", "founded_year", "is_active", "artist_count", "album_count",
        ]
```

<sub>[`serializers.py`, linhas 74-82](../codigo/serializers.py#L74-L82)</sub>

Se a annotation não existir, o DRF **omite** o campo em vez de falhar, por ele ser somente leitura. É o que acontece na resposta de um `POST /api/labels/`:

```http
POST /api/labels/
Content-Type: application/json

{
  "name": "Selo Novo",
  "country": "Brasil",
  "founded_year": 2026
}
```

Resposta `201`:

```jsonc
{
  "id": 7,
  "name": "Selo Novo",
  "country": "Brasil",
  "founded_year": 2026,
  "is_active": true
}
```

### `SerializerMethodField`

Para valores calculados em Python. O método se chama `get_<campo>` e recebe o objeto:

```python
class TrackSerializer(serializers.ModelSerializer):
    album_title = serializers.CharField(source="album.title", read_only=True)
    artist_name = serializers.CharField(source="album.artist.name", read_only=True)
    duration_display = serializers.SerializerMethodField()

    class Meta:
        model = Track
        fields = [
            "id", "album", "album_title", "artist_name", "title", "track_number",
            "duration_seconds", "duration_display", "is_explicit", "plays_count",
        ]
        extra_kwargs = {
            "track_number": {"min_value": 1},
            "duration_seconds": {"min_value": 1},
        }

    def get_duration_display(self, obj):
        return format_duration(obj.duration_seconds)
```

<sub>[`serializers.py`, linhas 143-160](../codigo/serializers.py#L143-L160)</sub>

```python
def format_duration(seconds):
    minutes, seconds = divmod(seconds or 0, 60)
    return f"{minutes}:{seconds:02d}"
```

<sub>[`serializers.py`, linhas 33-35](../codigo/serializers.py#L33-L35)</sub>

**Retorno:** o valor de `get_duration_display` vai direto para o JSON. Por exemplo, 311 segundos viram `"5:11"`.

Use para formatação e lógica de apresentação. Contas e contagens ficam melhor no banco.

### Dinheiro

```python
def money_field(**kwargs):
    return serializers.DecimalField(max_digits=12, decimal_places=2, read_only=True, **kwargs)
```

<sub>[`serializers.py`, linhas 29-30](../codigo/serializers.py#L29-L30)</sub>

O `DecimalField` arredonda para duas casas e devolve **texto** (`"57.90"`), para que o JavaScript não perca precisão ao converter para ponto flutuante.

## Serializers não devem fazer queries

Este método, inocente à primeira vista, faz uma query por playlist:

```python
def get_track_count(self, obj):
    return obj.entries.filter(track__is_explicit=False).count()
```

O gabarito calcula sobre o que a view já trouxe com `prefetch_related`:

```python
class PlaylistSerializer(serializers.ModelSerializer):
    entries = PlaylistEntrySerializer(many=True, read_only=True)
    track_count = serializers.SerializerMethodField()
    total_duration = serializers.SerializerMethodField()

    class Meta:
        model = Playlist
        fields = [
            "id", "name", "description", "created_at", "track_count", "total_duration", "entries",
        ]

    # len() e sum() sobre .all() reaproveitam o cache do prefetch.
    def get_track_count(self, obj):
        return len(obj.entries.all())

    def get_total_duration(self, obj):
        return format_duration(sum(e.track.duration_seconds for e in obj.entries.all()))
```

<sub>[`serializers.py`, linhas 270-286](../codigo/serializers.py#L270-L286)</sub>

`.all()` reaproveita o cache do prefetch; `.filter()` não. Os detalhes estão em [O prefetch só vale para `.all()`](../orm/03-relacionamentos.md#o-prefetch-só-vale-para-all).

**Regra prática:** cada campo aninhado, `source` com ponto ou annotation tem um correspondente no `queryset` da view.

| No serializer | Na view |
|---|---|
| `artist = ArtistSummarySerializer()` | `select_related("artist")` |
| `genres = GenreSummarySerializer(many=True)` | `prefetch_related("genres")` |
| `source="album.artist.name"` | `select_related("album__artist")` |
| `units_sold = IntegerField(read_only=True)` | `.with_stats()` ou `annotate(units_sold=...)` |

## Herança

O detalhe completo do álbum reaproveita o resumido e acrescenta dois campos:

```python
class AlbumFullSerializer(AlbumSerializer):
    tracks = AlbumTrackSerializer(many=True, read_only=True)
    reviews = AlbumReviewSerializer(many=True, read_only=True)

    class Meta(AlbumSerializer.Meta):
        fields = AlbumSerializer.Meta.fields + ["tracks", "reviews"]
```

<sub>[`serializers.py`, linhas 200-205](../codigo/serializers.py#L200-L205)</sub>

`Meta` também é herdada, para estender `fields` sem repetir a lista.

## Validação

Acontece nesta ordem:

1. **Cada campo:** tipo, tamanho, `min_value`, `choices`, `validators`.
2. **`validate_<campo>(valor)`**, para uma regra de um só campo.
3. **Validadores da classe**, como os gerados por `UniqueConstraint`.
4. **`validate(attrs)`**, para regras entre campos.

Os métodos devem **devolver** o valor. Em `validate_<campo>`, esquecer o `return` grava `None` sem avisar; em `validate`, o DRF acusa o erro.

### Limites que o DRF não deduz

`CheckConstraint` não vira validação. O gabarito repete a regra com `extra_kwargs`, e o erro 500 passa a ser um 400 legível:

```http
PATCH /api/albums/1/
Content-Type: application/json

{
  "price": "-1"
}
```

Resposta `400`:

```jsonc
{
  "price": [ "Certifque-se de que este valor seja maior ou igual a 0." ]
}
```

### `validate_<campo>`: ciclos na árvore

`GenreSerializer.validate_parent`, mostrado acima, sobe a árvore a partir do novo pai. Se encontrar o próprio gênero, haveria um ciclo:

```http
PATCH /api/genres/1/
Content-Type: application/json

{
  "parent": 3
}
```

Resposta `400`:

```jsonc
{
  "parent": [ "Um gênero não pode descender de si mesmo." ]
}
```

- **`self.instance`** é o objeto em edição, ou `None` na criação. Um gênero novo não pode ser ancestral de ninguém, por isso o laço nem começa.
- **Retorno:** o próprio `parent`.

A constraint do banco só impede que um gênero seja pai **de si mesmo**.

## `OrderWriteSerializer`: escrita aninhada

O caso mais completo: cria um pedido e seus itens em um só request.

```python
class OrderItemWriteSerializer(serializers.ModelSerializer):
    class Meta:
        model = OrderItem
        fields = ["album", "quantity"]
        extra_kwargs = {"quantity": {"min_value": 1}}
```

<sub>[`serializers.py`, linhas 367-371](../codigo/serializers.py#L367-L371)</sub>

```python
class OrderWriteSerializer(serializers.ModelSerializer):
    """Cria pedido e itens juntos. O preço unitário é copiado do álbum."""

    items = OrderItemWriteSerializer(many=True, write_only=True, required=False)

    class Meta:
        model = Order
        fields = ["id", "customer", "status", "coupon", "discount", "items"]
        extra_kwargs = {"discount": {"min_value": Decimal("0")}}

    def validate_items(self, items):
        albums = [item["album"] for item in items]
        if len(albums) != len(set(albums)):
            raise serializers.ValidationError("Álbum repetido: some as quantidades num item só.")
        return items

    def validate(self, attrs):
        items = attrs.get("items")
        if self.instance is None:
            if not items:
                raise serializers.ValidationError({"items": "Informe ao menos um item."})
            subtotal = sum(i["album"].price * i.get("quantity", 1) for i in items)
        else:
            if items is not None:
                raise serializers.ValidationError(
                    {"items": "Os itens não podem ser alterados depois de criado o pedido."}
                )
            subtotal = sum(i.quantity * i.unit_price for i in self.instance.items.all())

        discount = attrs.get("discount", getattr(self.instance, "discount", Decimal("0")))
        if discount > subtotal:
            raise serializers.ValidationError({"discount": "Desconto maior que o subtotal."})
        return attrs

    @transaction.atomic
    def create(self, validated_data):
        items = validated_data.pop("items")
        order = Order.objects.create(**validated_data)
        OrderItem.objects.bulk_create(
            OrderItem(order=order, unit_price=item["album"].price, **item) for item in items
        )
        return order
```

<sub>[`serializers.py`, linhas 374-415](../codigo/serializers.py#L374-L415)</sub>

**Os campos.** `items` é `write_only`, porque a resposta usa outro serializer, e `required=False`, porque um `PATCH` de status não envia itens. A obrigatoriedade na criação fica em `validate`.

**`validate_items`** recusa o mesmo álbum duas vezes, antes que a constraint `(order, album)` o faça com um erro 500. Devolve a lista.

**`validate`** separa dois casos:
- **Criação** (`self.instance is None`): exige itens e calcula o subtotal com o preço atual dos álbuns.
- **Edição:** recusa mudança nos itens e usa os preços já gravados.

Nos dois, o desconto não pode superar o subtotal. `attrs.get("discount", ...)` considera o valor já salvo quando o `PATCH` não o envia.

**`create`** retira `items` dos dados, porque `Order` não tem esse campo, e grava tudo em uma [transação](../orm/09-escrita.md#transações). O preço vem do álbum, nunca do cliente.

```http
POST /api/orders/
Content-Type: application/json

{
  "customer": 1,
  "discount": "5.00",
  "items": [
    {
      "album": 28,
      "quantity": 2
    }
  ]
}
```

Resposta `201`:

```jsonc
{
  "id": 61,
  "customer": { "id": 1, "name": "Ana Beatriz Lima", "email": "ana.lima@example.com" },
  "status": "pending",
  "status_display": "Pendente",
  "created_at": "2026-12-30T20:47:47.242727-03:00",
  "coupon": null,
  "discount": "5.00",
  "item_count": 2,
  "subtotal": "115.80",
  "total": "110.80",
  "items": [
    {
      "id": 131,
      "order": 61,
      "album": 28,
      "album_title": "Ashen Throne",
      "quantity": 2,
      "unit_price": "57.90",
      "line_total": "115.80"
    }
  ]
}
```

```http
POST /api/orders/
Content-Type: application/json

{
  "customer": 1,
  "items": [
    {
      "album": 28
    },
    {
      "album": 28
    }
  ]
}
```

Resposta `400`:

```jsonc
{
  "items": [ "Álbum repetido: some as quantidades num item só." ]
}
```

O estoque **não** é baixado. É um bom exercício extra: veja [`F` em `update`](../orm/09-escrita.md#atualizar-com-f).

## Todas as classes do gabarito

| Classe | Uso | Destaque |
|---|---|---|
| `LabelSummarySerializer` e outros `*Summary*` | Dentro de outros | Poucos campos |
| `LabelSerializer`, `TagSerializer` | CRUD | Contagens por annotation |
| `GenreSerializer` | CRUD | `validate_parent` |
| `ArtistSerializer`, `ArtistWriteSerializer` | Leitura, escrita | Selo e perfil aninhados |
| `ArtistProfileSerializer`, `NestedArtistProfileSerializer` | CRUD, dentro do artista | JSON livre em `metadata` |
| `TrackSerializer`, `AlbumTrackSerializer` | CRUD, dentro do álbum | `duration_display` |
| `AlbumSerializer`, `AlbumWriteSerializer` | Leitura, escrita | Aninhados e annotations |
| `AlbumFullSerializer`, `AlbumReviewSerializer` | [`/full/`](04-endpoints.md#álbum-completo) | Herança |
| `AlbumStatsSerializer`, `AlbumRankingSerializer` | [`/stats/`](04-endpoints.md#estatísticas-de-álbuns), [`/ranking/`](04-endpoints.md#ranking-por-formato) | Só leitura |
| `RestockSerializer` | [`/restock/`](04-endpoints.md#reposição-de-estoque) | `Serializer` sem model |
| `TopTrackSerializer` | [`/top-per-album/`](04-endpoints.md#faixas-mais-tocadas-por-álbum) | Herança |
| `PlaylistSerializer`, `PlaylistWriteSerializer` | Leitura, escrita | Totais sobre o prefetch |
| `PlaylistTrackSerializer`, `PlaylistEntrySerializer` | CRUD, dentro da playlist | `source` longo |
| `CustomerSerializer`, `CustomerSpendingSerializer` | CRUD, [`/spending/`](04-endpoints.md#gastos-por-cliente) | Annotations |
| `OrderSerializer`, `OrderWriteSerializer` | Leitura, escrita | Escrita aninhada |
| `OrderItemSerializer`, `OrderItemWriteSerializer` | Leitura, dentro do pedido | `line_total` |
| `ReviewSerializer` | CRUD | `rating` validado pelo model |

## Experimente

1. Acrescente `age` ao artista, calculado a partir de `formed_year`, tratando os nulos.
2. Impeça reviews de clientes que nunca compraram o álbum.
3. Aceite `genres` por slug na escrita, com `SlugRelatedField`.

## Veja também

- [ViewSets](02-viewsets.md) e [Relacionamentos e N+1](../orm/03-relacionamentos.md)
- [Desafio 4](../desafios.md#4-serializers-de-leitura-e-de-escrita), [5](../desafios.md#5-erros-do-banco-viram-respostas-http) e [7](../desafios.md#7-pedido-com-itens-aninhados)
- Oficial: [serializers](https://www.django-rest-framework.org/api-guide/serializers/), [campos](https://www.django-rest-framework.org/api-guide/fields/), [relações](https://www.django-rest-framework.org/api-guide/relations/), [validadores](https://www.django-rest-framework.org/api-guide/validators/)

---

[← Escrita e integridade](../orm/09-escrita.md) · [Índice](../README.md) · [ViewSets →](../drf/02-viewsets.md)
