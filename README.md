# qset

Laboratório para estudar a ORM do Django e o DRF sobre um catálogo musical com loja.
SQLite local, sem Docker e sem autenticação na API.

## Começando

```bash
poetry install
poetry run python manage.py migrate     # cria as tabelas e popula o banco
poetry run python manage.py runserver   # http://127.0.0.1:8000/api/
```

## Comandos úteis

```bash
poetry run python manage.py shell_plus --print-sql   # IPython com os models importados
poetry run python manage.py test lab
poetry run python manage.py createsuperuser          # só para o /admin/
```

Recomeçar com os dados originais (apaga tudo o que houver no app `lab`):

```bash
poetry run python manage.py migrate lab zero
poetry run python manage.py migrate
```

## SQL no console

`DEBUG_SQL` em `config/settings.py` imprime as queries do servidor, do `shell` e do
`migrate`. Deixe `False` para silenciar. O `shell_plus --print-sql` imprime o SQL
formatado por conta própria, independentemente dessa variável.

## Onde olhar

| Assunto | Arquivo |
|---|---|
| Models, constraints, auto-relacionamento, M:N com through | `lab/models.py` |
| `Subquery`, `OuterRef`, `Exists`, `Coalesce` | `lab/querysets.py` |
| `Window`, `Case/When`, `Prefetch`, `TruncMonth`, `F` | `lab/views.py` |
| Serializers de leitura e de escrita | `lab/serializers.py` |
| Filtros | `lab/filters.py` |
| Dados do seed | `lab/migrations/_seed_data.py` |

## Endpoints de estudo

| Endpoint | Demonstra |
|---|---|
| `GET /api/albums/{id}/full/` | `Prefetch` aninhado e `select_related` |
| `GET /api/albums/stats/` | `annotate` com `Subquery` e `aggregate` |
| `GET /api/albums/ranking/?top=3` | `Rank` particionado por formato |
| `POST /api/albums/{id}/restock/` | atualização atômica com `F()` |
| `GET /api/tracks/top-per-album/?n=3` | `RowNumber` e filtro sobre window |
| `GET /api/customers/spending/` | `Case/When`, `Exists`, somas |
| `GET /api/orders/monthly-summary/` | `TruncMonth` e agregação condicional |
| `GET /api/genres/tree/` | hierarquia montada com 1 query |

Exemplos de filtros:

```
/api/albums/?genre=rock&price_max=100&in_stock=true&ordering=-units_sold
/api/artists/?has_label=false
/api/orders/?status=paid&status=shipped&created_after=2026-01-01
/api/reviews/?has_comment=false&rating_min=4
```

## Para experimentar no shell

```python
# N+1: compare o SQL das duas linhas
[a.artist.name for a in Album.objects.all()]
[a.artist.name for a in Album.objects.select_related("artist")]

# Linhas duplicadas em M:N
Album.objects.filter(tags__slug__in=["classico", "cult"]).count()
Album.objects.filter(tags__slug__in=["classico", "cult"]).distinct().count()

# Somas infladas por dois JOINs, contra a versão com Subquery
sold = Q(order_items__order__status__in=["paid", "shipped"])
Album.objects.annotate(
    sold=Sum("order_items__quantity", filter=sold), n=Count("reviews")
).values("title", "sold", "n")
Album.objects.with_stats().values("title", "units_sold", "review_count")
```

Em cada par, compare as duas versões: a segunda é a recomendada.

## Limites do SQLite

- Não há `__contains` nem `__contained_by` em `JSONField`.
- Não há `distinct("campo")`.
- `select_for_update()` não tem efeito.
- Agregações de decimais pedem `output_field` explícito.

`Album.average_rating` é um cache: a API o recalcula ao gravar reviews e ao excluir
clientes. Alterações pelo admin ou pelo shell não o atualizam; use
`Album.objects.all().refresh_average_rating()`.
