# ViewSets

Um ViewSet reúne as operações de um recurso em uma classe. Aqui você vê o que o `ModelViewSet` faz sozinho e onde encaixar o seu comportamento.

> Os trechos vêm de [`docs/codigo/views.py`](../codigo/views.py). No projeto, `lab/views.py` tem só `queryset` e `serializer_class`.

## O que você ganha de graça

`ModelViewSet` junta cinco mixins a uma classe base, `GenericViewSet`. Isto é, em essência, o que `create` e `list` fazem:

```python
def create(self, request, *args, **kwargs):
    serializer = self.get_serializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    self.perform_create(serializer)          # serializer.save()
    return Response(serializer.data, status=201)

def list(self, request, *args, **kwargs):
    queryset = self.filter_queryset(self.get_queryset())
    page = self.paginate_queryset(queryset)
    serializer = self.get_serializer(page, many=True)
    return self.get_paginated_response(serializer.data)
```

| Classe base | Ações |
|---|---|
| `ModelViewSet` | Todas |
| `ReadOnlyModelViewSet` | `list` e `retrieve` |
| `GenericViewSet` + mixins | Só as que você escolher |
| `ViewSet` | Nenhuma: você escreve tudo |

## Onde interferir

Prefira o ponto mais específico. Quanto menos você reescreve, menos precisa manter.

| Quero mudar | Sobrescreva |
|---|---|
| Os dados disponíveis | `queryset` ou `get_queryset()` |
| O serializer conforme a ação | `get_serializer_class()` |
| O que acontece ao gravar | `perform_create`, `perform_update`, `perform_destroy` |
| O formato da resposta | `create`, `update`, `list` |
| Acrescentar uma operação | [`@action`](03-rotas-e-paginacao.md#action-rotas-extras) |

`self.action` traz o nome da ação em curso: `"list"`, `"create"`, `"restock"`.

### `queryset` ou `get_queryset()`

O atributo basta quando a consulta é sempre a mesma. Use o método quando ela depende da ação, do usuário ou da URL. Ele devolve uma cópia nova a cada request; se você usar `self.queryset` diretamente, o cache do primeiro request serviria a todos.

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

Só a ação `full` paga pelas duas queries a mais.

## `LabModelViewSet`: exclusão protegida

Excluir um cliente com pedidos lança [`ProtectedError`](../02-modelos.md#o-que-acontece-ao-excluir), que o DRF não conhece e transforma em erro 500. A classe base do gabarito o converte em 409 (*Conflict*):

```python
class ProtectedObjectError(APIException):
    status_code = status.HTTP_409_CONFLICT
    default_detail = "Não é possível excluir: há registros que dependem deste."
    default_code = "protected"
```

<sub>[`views.py`, linhas 52-55](../codigo/views.py#L52-L55)</sub>

```python
class LabModelViewSet(viewsets.ModelViewSet):
    def perform_destroy(self, instance):
        try:
            instance.delete()
        except ProtectedError as error:
            raise ProtectedObjectError() from error
```

<sub>[`views.py`, linhas 58-63](../codigo/views.py#L58-L63)</sub>

- **`APIException`** é a base das exceções que o DRF sabe responder. Basta definir status, mensagem e código.
- **`raise ... from error`** preserva a causa original no log.
- **Retorno de `perform_destroy`:** nenhum. Quem responde 204 é `destroy()`.

```http
DELETE /api/customers/1/
```

Resposta `409`:

```jsonc
{
  "detail": "Não é possível excluir: há registros que dependem deste."
}
```

## `ReadWriteViewSet`

Escreve com um serializer e responde com outro:

```python
class ReadWriteViewSet(LabModelViewSet):
    """Escreve com `write_serializer_class` e responde com o serializer de leitura."""

    write_serializer_class = None

    def get_serializer_class(self):
        if self.action in ("create", "update", "partial_update"):
            return self.write_serializer_class
        return super().get_serializer_class()

    def _read_response(self, instance, **kwargs):
        # Busca de novo para incluir annotations e prefetches atualizados.
        fresh = self.get_queryset().get(pk=instance.pk)
        serializer = self.serializer_class(fresh, context=self.get_serializer_context())
        return Response(serializer.data, **kwargs)

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        self.perform_create(serializer)
        return self._read_response(serializer.instance, status=status.HTTP_201_CREATED)

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop("partial", False)
        serializer = self.get_serializer(self.get_object(), data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        self.perform_update(serializer)
        return self._read_response(serializer.instance)
```

<sub>[`views.py`, linhas 66-93](../codigo/views.py#L66-L93)</sub>

**`get_serializer_class`** devolve a **classe** adequada à ação. O navegador da API também a usa para montar os formulários.

**`_read_response`** devolve um `Response` com o serializer de leitura. Busca o objeto de novo por dois motivos: o objeto recém-salvo não tem as annotations do `queryset`, e um prefetch anterior estaria desatualizado depois de mudar gêneros ou tags.

**`create`** repete o fluxo padrão, mas termina em `_read_response`, com status 201.

**`update`** atende `PUT` e `PATCH`. O DRF chama `partial_update`, que por sua vez chama `update(partial=True)`.

O custo é uma leitura a mais por escrita, em troca de respostas sempre no mesmo formato.

## `perform_create`, `perform_update` e `perform_destroy`

São o lugar dos efeitos colaterais. Ao gravar uma review, a nota média do álbum precisa acompanhar:

```python
class ReviewViewSet(LabModelViewSet):
    queryset = Review.objects.select_related("album", "customer")
    serializer_class = serializers.ReviewSerializer
    filterset_class = filters.ReviewFilter
    search_fields = ["comment", "album__title", "customer__name"]
    ordering_fields = ["rating", "created_at"]

    @staticmethod
    def _refresh_ratings(*album_ids):
        Album.objects.filter(pk__in=album_ids).refresh_average_rating()

    @transaction.atomic
    def perform_create(self, serializer):
        review = serializer.save()
        self._refresh_ratings(review.album_id)

    @transaction.atomic
    def perform_update(self, serializer):
        previous_album_id = serializer.instance.album_id
        review = serializer.save()
        self._refresh_ratings(previous_album_id, review.album_id)

    @transaction.atomic
    def perform_destroy(self, instance):
        album_id = instance.album_id
        super().perform_destroy(instance)
        self._refresh_ratings(album_id)
```

<sub>[`views.py`, linhas 406-432](../codigo/views.py#L406-L432)</sub>

| Método | Particularidade |
|---|---|
| `perform_create` | O álbum só é conhecido depois de `save()` |
| `perform_update` | A review pode ter mudado de álbum: recalcula os dois |
| `perform_destroy` | Guarda o `album_id` antes de excluir |

`transaction.atomic` garante que review e média mudem juntas. O cálculo é o [`refresh_average_rating`](../orm/08-managers.md#albumquerysetrefresh_average_rating).

Excluir um cliente remove suas reviews em cascata, então a view de clientes tem o mesmo cuidado:

```python
@transaction.atomic
def perform_destroy(self, instance):
    # As reviews somem em cascata; a média dos álbuns precisa acompanhar.
    album_ids = list(instance.reviews.values_list("album_id", flat=True))
    super().perform_destroy(instance)
    Album.objects.filter(pk__in=album_ids).refresh_average_rating()
```

<sub>[`views.py`, linhas 324-329](../codigo/views.py#L324-L329)</sub>

**E os sinais?** `post_save` e `post_delete` cobririam também o admin, mas espalham a lógica e não disparam em `bulk_create` e `update()`. Aqui a escolha foi deixar o efeito visível na view.

## `queryset` de cada recurso

| ViewSet | Estratégia | Leia |
|---|---|---|
| `LabelViewSet` | Dois `Count` com `distinct=True` | [Somas infladas](../orm/04-agregacao.md#três-saídas) |
| `GenreViewSet` | `select_related("parent")` e `Count` | [Agregação](../orm/04-agregacao.md) |
| `TagViewSet` | `Count` | [Agregação](../orm/04-agregacao.md) |
| `ArtistViewSet` | `select_related("label", "profile")` | [`select_related`](../orm/03-relacionamentos.md#select_related-join) |
| `ArtistProfileViewSet`, `TrackViewSet`, `PlaylistTrackViewSet`, `OrderItemViewSet`, `ReviewViewSet` | `select_related` | [`select_related`](../orm/03-relacionamentos.md#select_related-join) |
| `AlbumViewSet` | `with_relations().with_stats()` | [Managers](../orm/08-managers.md#albumquerysetwith_stats) |
| `PlaylistViewSet` | `Prefetch` em três níveis | [`Prefetch`](../orm/03-relacionamentos.md#prefetch-controlar-a-segunda-query) |
| `CustomerViewSet` | `with_spending()` | [Managers](../orm/08-managers.md#customerquerysetwith_spending) |
| `OrderViewSet` | `Prefetch` e `with_totals()` | [Managers](../orm/08-managers.md#orderquerysetwith_totals) |

```python
class OrderViewSet(ReadWriteViewSet):
    queryset = (
        Order.objects.select_related("customer")
        .prefetch_related(
            Prefetch("items", queryset=OrderItem.objects.select_related("album").order_by("id"))
        )
        .with_totals()
        .order_by("-created_at", "-id")
    )
    serializer_class = serializers.OrderSerializer
    write_serializer_class = serializers.OrderWriteSerializer
    filterset_class = filters.OrderFilter
    search_fields = ["customer__name", "customer__email", "coupon"]
    ordering_fields = ["created_at", "total", "item_count"]
```

<sub>[`views.py`, linhas 353-366](../codigo/views.py#L353-L366)</sub>

`OrderItemViewSet` é somente leitura: itens nascem com o pedido e não mudam depois. Outros métodos recebem 405:

```http
DELETE /api/order-items/1/
```

Resposta `405`:

```jsonc
{
  "detail": "Método \"DELETE\" não é permitido."
}
```

## Validar parâmetros da URL

Parâmetros próprios, como `?top=3`, chegam como texto e precisam de verificação:

```python
def positive_int_param(request, name, default):
    raw = request.query_params.get(name)
    if raw is None:
        return default
    if not raw.isdigit() or int(raw) < 1:
        raise ValidationError({name: "Informe um inteiro maior que zero."})
    return int(raw)
```

<sub>[`views.py`, linhas 96-102](../codigo/views.py#L96-L102)</sub>

**Retorno:** o inteiro, ou `default` se o parâmetro não veio. Um valor inválido vira 400, e não um erro 500 de `int("x")`:

```http
GET /api/albums/ranking/?top=x
```

Resposta `400`:

```jsonc
{
  "top": "Informe um inteiro maior que zero."
}
```

## Experimente

1. Reescreva `TagViewSet` com `GenericViewSet` e só os mixins de listar e criar.
2. Faça a listagem de clientes esconder o e-mail, mantendo-o no detalhe.
3. Reproduza `ReviewViewSet` com sinais e compare os prós e contras.

## Veja também

- [Serializers](01-serializers.md) e [Rotas e paginação](03-rotas-e-paginacao.md)
- [Desafio 5](../desafios.md#5-erros-do-banco-viram-respostas-http) e [desafio 8](../desafios.md#8-nota-média-em-dia)
- Oficial: [ViewSets](https://www.django-rest-framework.org/api-guide/viewsets/), [views genéricas](https://www.django-rest-framework.org/api-guide/generic-views/), [exceções](https://www.django-rest-framework.org/api-guide/exceptions/)
- [Classy DRF](https://www.cdrf.co/), para navegar pelos métodos de cada classe

---

[← Serializers](../drf/01-serializers.md) · [Índice](../README.md) · [Rotas e paginação →](../drf/03-rotas-e-paginacao.md)
