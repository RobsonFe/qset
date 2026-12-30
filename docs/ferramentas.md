# Ferramentas

O que o projeto oferece para experimentar consultas e medir o que elas custam.

## `shell_plus`

```bash
poetry run python manage.py shell_plus
poetry run python manage.py shell_plus --print-sql
```

É o shell do Django, dentro do IPython, com tudo já importado: os models, `Q`, `F`, `Count`, `Sum`, `Case`, `When`, `Exists`, `OuterRef`, `Subquery`, `Prefetch`, `transaction`, `timezone` e `reverse`. O projeto acrescenta `Value`, `Window`, `Coalesce`, `TruncMonth`, `Rank`, `DenseRank` e `RowNumber`, em `SHELL_PLUS_IMPORTS` no `settings.py`. Inclua ali o que você usar sempre.

| Opção | Efeito |
|---|---|
| `--print-sql` | Mostra cada query, formatada, com o tempo |
| `--print-sql-location` | Mostra também a linha de código que a gerou |
| `--truncate-sql N` | Corta queries longas em N caracteres |
| `--quiet-load` | Não lista os imports ao abrir |
| `-c "código"` | Executa e sai |

### Recursos úteis do IPython

| Digite | Para |
|---|---|
| `Album.objects.<Tab>` | Completar nomes |
| `Album.objects.filter?` | Ver a documentação |
| `Album.objects.filter??` | Ver o código-fonte |
| `_` | Usar o último resultado |
| `%timeit list(Album.objects.all())` | Medir o tempo, com várias repetições |
| `%paste` | Colar um bloco preservando a indentação |
| `%history` | Rever o que foi digitado |

### Experimentar sem estragar os dados

Envolva a escrita em uma transação que será desfeita:

```python
with transaction.atomic():
    Album.objects.update(price=0)
    print(Album.objects.filter(price=0).count())
    transaction.set_rollback(True)

Album.objects.filter(price=0).count()  # → 0
```

O `print` mostra 30, mas nada foi gravado. Se preferir recomeçar, veja [Recomeçar do zero](01-comecando.md#recomeçar-do-zero).

## Ver o SQL

| Onde | Como |
|---|---|
| No `runserver` | `DEBUG_SQL = True` no `settings.py` |
| No shell | `shell_plus --print-sql` |
| De um queryset, sem executar | `print(qs.query)` |
| Em um trecho de código | [`CaptureQueriesContext`](#contar-queries) |

`DEBUG_SQL` só tem efeito com `DEBUG = True`. Desligue-o se a saída incomodar, por exemplo durante um `migrate`.

## Contar queries

```python
from django.db import connection
from django.test.utils import CaptureQueriesContext

with CaptureQueriesContext(connection) as queries:
    [a.artist.name for a in Album.objects.all()[:5]]

len(queries)  # → 6
queries[1]["sql"]
# → 'SELECT "lab_artist"."id", "lab_artist"."name", "lab_artist"."country", "lab_artist"."formed_year", "lab_artist"."label_id", "lab_artist"."is_active" FROM "lab_artist" WHERE "lab_artist"."id" = 9 LIMIT 21'
```

Para medir um endpoint inteiro, use o cliente de testes:

```python
from django.test import Client

client = Client(headers={"host": "localhost"})

with CaptureQueriesContext(connection) as queries:
    client.get("/api/albums/")

len(queries)
```

Em testes, `self.assertNumQueries(5)` falha se o número mudar.

## `explain()`

Mostra como o banco pretende executar a consulta:

```python
print(Album.objects.filter(artist__country="Brasil").order_by().explain())
```

```text
4 0 216 SCAN lab_artist
8 0 60 SEARCH lab_album USING INDEX lab_album_artist_id_75d56827 (artist_id=?)
```

| Termo do SQLite | Significado |
|---|---|
| `SCAN` | Percorre a tabela inteira |
| `SEARCH ... USING INDEX` | Usa um índice |
| `USE TEMP B-TREE FOR ORDER BY` | Ordena à parte, sem índice |

Aqui o banco percorre os artistas, porque `country` não tem índice, e usa o índice da chave estrangeira para achar os álbuns. Com 15 artistas isso é ótimo. `SCAN` só preocupa em tabelas grandes.

## `show_urls`

```bash
poetry run python manage.py show_urls
```

Lista cada URL, a view e o nome da rota. Ajuda a conferir o que uma [`@action`](drf/03-rotas-e-paginacao.md#action-rotas-extras) criou.

## Outros comandos do django-extensions

| Comando | Faz |
|---|---|
| `list_model_info --model lab.Album` | Lista campos, relações e métodos de um model |
| `runscript nome` | Executa `scripts/nome.py` com o Django carregado |
| `print_settings` | Mostra as configurações em vigor |
| `validate_templates` | Procura erros de sintaxe em templates |

`reset_db` também existe e **apaga o banco inteiro**. Prefira [recomeçar pelo `migrate`](01-comecando.md#recomeçar-do-zero).

## Testes

```bash
poetry run python manage.py test lab                                     # a base
poetry run python manage.py test lab.test_desafios.RankingTests          # um desafio
```

O banco de testes é criado em memória, passa pelas migrações e já nasce com o seed. Seus dados não são tocados.

## Veja também

- [Relacionamentos e N+1](orm/03-relacionamentos.md)
- [Desafios](desafios.md)
- Oficial: [`shell_plus`](https://django-extensions.readthedocs.io/en/latest/shell_plus.html), [comandos](https://django-extensions.readthedocs.io/en/latest/command_extensions.html), [IPython](https://ipython.readthedocs.io/en/stable/interactive/tutorial.html), [`explain`](https://docs.djangoproject.com/en/6.1/ref/models/querysets/#explain), [ferramentas de teste](https://docs.djangoproject.com/en/6.1/topics/testing/tools/)

---

[← Referência dos filtros](filtros/03-referencia.md) · [Índice](README.md) · [Desafios →](desafios.md)
