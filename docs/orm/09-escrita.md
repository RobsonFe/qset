# Escrita e integridade

Criar, atualizar e excluir com segurança, inclusive quando várias pessoas escrevem ao mesmo tempo.

## Criar

| Método | Queries | Observação |
|---|---|---|
| `create(**campos)` | 1 | Devolve o objeto |
| `Model(...)` + `save()` | 1 | Útil para ajustar antes de gravar |
| `bulk_create([...])` | 1 por lote | Não chama `save()` nem dispara sinais |
| `get_or_create(..., defaults={})` | 1 a 2+ | Devolve `(objeto, criado)` |
| `update_or_create(..., defaults={})` | 2+ | Atualiza se já existir |

```python
Tag.objects.get_or_create(slug="cult", defaults={"name": "Outro nome"})  # → (<Tag: Cult>, False)
Tag.objects.get_or_create(slug="lo-fi", defaults={"name": "Lo-fi"})  # → (<Tag: Lo-fi>, True)
```

Os argumentos comuns servem para **procurar**; `defaults` só é usado ao criar. Na primeira linha a tag já existia, e o nome foi mantido. O [seed](../../lab/migrations/_seed_data.py) usa esse padrão para poder rodar de novo sem duplicar nem sobrescrever.

`get_or_create` só é seguro contra duplicatas quando há uma constraint única sobre os campos da busca.

```python
tags = Tag.objects.bulk_create([Tag(name=f"Tag {n}", slug=f"tag-{n}") for n in range(3)])
len(tags)  # → 3
```

## Atualizar com `F`

Dois atendentes repõem o estoque ao mesmo tempo:

```python
album = Album.objects.get(pk=1)   # os dois leem estoque 4
album.stock += 10                 # os dois calculam 14
album.save()                      # o segundo apaga a soma do primeiro
```

Com `F`, a soma acontece no banco:

```python
Album.objects.filter(pk=1).update(stock=F("stock") + 10)  # → 1
Album.objects.get(pk=1).stock  # → 14
```

```sql
UPDATE lab_album
SET stock = (lab_album.stock + 10)
WHERE lab_album.id = 1
```

**Retorno de `update()`:** o número de linhas alteradas. Zero significa que nada casou com o filtro, o que permite uma baixa de estoque segura:

```python
Album.objects.filter(pk=9, stock__gte=2).update(stock=F("stock") - 2)  # → 0
```

O álbum 9 tem uma unidade, então nada foi alterado, e o código sabe disso.

### O que `update()` não faz

- Não chama `save()` nem dispara os sinais `pre_save` e `post_save`.
- Não atualiza campos `auto_now`.
- Não muda objetos já carregados. Use `refresh_from_db()`.
- Não aceita `F` com relações, como `F("artist__formed_year")`. Use uma [`Subquery`](05-subquery-e-exists.md).

Para gravar só alguns campos de um objeto carregado, use `album.save(update_fields=["price"])`.

### No gabarito

```python
@action(detail=True, methods=["post"])
def restock(self, request, pk=None):
    """Soma ao estoque com F(), sem condição de corrida."""
    album = self.get_object()
    serializer = self.get_serializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    Album.objects.filter(pk=album.pk).update(
        stock=F("stock") + serializer.validated_data["quantity"]
    )
    return self._read_response(album)
```

<sub>[`views.py`, linhas 253-262](../codigo/views.py#L253-L262)</sub>

A resposta busca o álbum de novo, porque a instância em memória ainda tem o estoque antigo.

## Transações

`atomic` garante tudo ou nada:

```python
from django.db import IntegrityError

try:
    with transaction.atomic():
        tag = Tag.objects.create(name="Temporária", slug="temporaria")
        Tag.objects.create(name="Repetida", slug="cult")   # slug já existe
except IntegrityError as error:
    message = str(error)

message  # → 'UNIQUE constraint failed: lab_tag.slug'
Tag.objects.filter(slug="temporaria").exists()  # → False
```

A primeira tag foi desfeita junto com a segunda.

- **Capture a exceção fora do bloco `atomic`**, como acima. Capturá-la dentro deixa a transação inutilizável.
- `atomic` pode ser aninhado; os blocos internos viram *savepoints*.
- Efeitos externos, como e-mails, vão em `transaction.on_commit(...)`, que só executa se tudo for confirmado.

### No gabarito

Um pedido e seus itens nascem juntos:

```python
@transaction.atomic
def create(self, validated_data):
    items = validated_data.pop("items")
    order = Order.objects.create(**validated_data)
    OrderItem.objects.bulk_create(
        OrderItem(order=order, unit_price=item["album"].price, **item) for item in items
    )
    return order
```

<sub>[`serializers.py`, linhas 408-415](../codigo/serializers.py#L408-L415)</sub>

Uma review e a nota média mudam juntas:

```python
@transaction.atomic
def perform_update(self, serializer):
    previous_album_id = serializer.instance.album_id
    review = serializer.save()
    self._refresh_ratings(previous_album_id, review.album_id)
```

<sub>[`views.py`, linhas 422-426](../codigo/views.py#L422-L426)</sub>

Se a review mudou de álbum, os **dois** álbuns precisam ser recalculados. Por isso o anterior é guardado antes de `save()`.

### `select_for_update`

Trava as linhas lidas até o fim da transação. **No SQLite não tem efeito**, pois o banco inteiro admite um só escritor por vez. No PostgreSQL seria a forma de ler, decidir em Python e gravar com segurança.

## Constraints

Validação em Python pode ser contornada pelo shell, por `update()` ou por outro sistema. A constraint do banco, não:

```python
Album.objects.filter(pk=1).update(price=-1)
# → IntegrityError: CHECK constraint failed: album_price_gte_0
```

| Tipo | Exemplo no projeto | Quem mais verifica |
|---|---|---|
| `UniqueConstraint` | `(album, track_number)` | `full_clean()`, admin e `ModelSerializer` |
| `CheckConstraint` | `price >= 0` | `full_clean()` e admin |
| `validators=[...]` do campo | `rating` de 1 a 5 | `full_clean()`, admin e `ModelSerializer`; o banco não |

O `ModelSerializer` **não** converte `CheckConstraint` em validação. É por isso que um preço negativo dá erro 500 no CRUD mínimo. Veja [Validação](../drf/01-serializers.md#validação).

`save()` não chama `full_clean()`. Se quiser validar fora do admin e dos serializers, chame-o:

```python
album = Album.objects.get(pk=1)
album.price = -1
album.full_clean()
# → ValidationError: {'__all__': ['Restrição "album_price_gte_0" foi violada.']}
```

### Constraints e `update` em massa

O SQLite verifica a unicidade a cada linha alterada, não ao fim do comando. Renumerar as faixas de um álbum pode falhar no meio do caminho:

```python
Track.objects.filter(album_id=1).update(track_number=F("track_number") + 1)
# → IntegrityError: UNIQUE constraint failed: lab_track.album_id, lab_track.track_number
```

É o motivo de `PlaylistTrack.position` não ter constraint única.

## Excluir

```python
Tag.objects.filter(slug="lo-fi").delete()  # → (1, {'lab.Tag': 1})
```

**Retorno:** o total de objetos excluídos e o detalhe por model, incluindo os que caíram em cascata.

A cascata é feita pelo Django, que busca os dependentes antes de excluir. Relações `PROTECT` lançam `ProtectedError`. Veja [o que acontece ao excluir](../02-modelos.md#o-que-acontece-ao-excluir) e como o gabarito [responde 409](../drf/02-viewsets.md#labmodelviewset-exclusão-protegida).

## Experimente

1. Escreva uma função que baixe o estoque de todos os itens de um pedido, ou de nenhum.
2. Renumere as faixas de um álbum sem violar a constraint. Dica: dois `update`, ou `bulk_update`.
3. Aplique 10% de desconto aos álbuns parados, sem nenhuma venda, em um único comando.

## Veja também

- [`Case` em `update`](06-expressoes.md#em-update)
- [Desafio 6](../desafios.md#6-reposição-de-estoque), [7](../desafios.md#7-pedido-com-itens-aninhados) e [8](../desafios.md#8-nota-média-em-dia)
- Oficial: [transações](https://docs.djangoproject.com/en/6.1/topics/db/transactions/), [`update`](https://docs.djangoproject.com/en/6.1/ref/models/querysets/#update), [constraints](https://docs.djangoproject.com/en/6.1/ref/models/constraints/), [validação de objetos](https://docs.djangoproject.com/en/6.1/ref/models/instances/#validating-objects)

---

[← Managers e QuerySets próprios](../orm/08-managers.md) · [Índice](../README.md) · [Serializers →](../drf/01-serializers.md)
