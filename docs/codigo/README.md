# Gabarito

A implementação completa da API, em arquivos prontos para copiar. É **uma** solução, não a única: compare com a sua depois de tentar.

| Arquivo | Conteúdo | Explicado em |
|---|---|---|
| [`querysets.py`](querysets.py) | Annotations reutilizáveis | [Managers e QuerySets próprios](../orm/08-managers.md) |
| [`serializers.py`](serializers.py) | Leitura, escrita, validação | [Serializers](../drf/01-serializers.md) |
| [`filters.py`](filters.py) | Os 13 `FilterSet` | [Filtros](../filtros/README.md) |
| [`views.py`](views.py) | ViewSets e ações extras | [ViewSets](../drf/02-viewsets.md), [Endpoints avançados](../drf/04-endpoints.md) |
| [`urls.py`](urls.py) | Rotas | [Rotas e paginação](../drf/03-rotas-e-paginacao.md) |
| [`test_desafios.py`](test_desafios.py) | Testes dos exercícios | [Desafios](../desafios.md) |

Aqui os arquivos são apenas material de leitura: o projeto não os importa. Os `import` relativos (`from .models import ...`) só funcionam dentro de `lab/`.

## Ativar o gabarito

> Isto **substitui** `views.py`, `serializers.py` e `urls.py` de `lab/`. Salve o seu trabalho antes, com um commit ou em outra branch.

1. Copie os arquivos:

   ```bash
   cp docs/codigo/{querysets,serializers,filters,views,urls,test_desafios}.py lab/
   ```

   No PowerShell:

   ```powershell
   "querysets","serializers","filters","views","urls","test_desafios" |
     ForEach-Object { Copy-Item "docs/codigo/$_.py" lab/ }
   ```

2. Ligue os managers em `lab/models.py`, conforme [Ativar no projeto](../orm/08-managers.md#ativar-no-projeto). Sem esse passo, a API falha com `AttributeError`, por exemplo em `with_stats`.

3. Confira:

   ```bash
   poetry run python manage.py makemigrations --check --dry-run
   poetry run python manage.py test lab
   ```

   Não há migração a criar, e todos os testes devem passar.

## Voltar ao CRUD mínimo

Se você não tiver alterações suas para preservar:

```bash
git restore lab/models.py lab/views.py lab/serializers.py lab/urls.py
```

Depois exclua de `lab/` os arquivos `querysets.py`, `filters.py` e `test_desafios.py`.

## Usar só uma parte

| Quero só... | Copie | Depende de |
|---|---|---|
| Os managers | `querysets.py` e as linhas em `models.py` | Nada |
| Os filtros | `filters.py`, e `filterset_class` em cada view | `GenreQuerySet`, para `?genre=` |
| Os serializers | `serializers.py` | Annotations nas views, para os campos calculados |

## Veja também

- [Índice do guia](../README.md)
- [Desafios](../desafios.md)

---

[← Desafios](../desafios.md) · [Índice](../README.md)
