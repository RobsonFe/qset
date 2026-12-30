# Guia do laboratório

O `qset` é um laboratório para praticar a ORM do Django e o Django REST Framework. O app `lab` traz os models, um banco populado e um CRUD mínimo. **As views e os serializers mais elaborados quem escreve é você.** Este guia explica cada técnica, propõe desafios e guarda uma solução completa para consulta.

## Como estudar

1. Rode o projeto e faça seus primeiros requests em [Começando](01-comecando.md).
2. Leia uma página da trilha e execute os exemplos no `shell_plus`.
3. Escolha um [desafio](desafios.md) e escreva a solução em `lab/`.
4. Rode o teste do desafio.
5. Compare com o [gabarito](codigo/README.md). Há mais de uma solução boa.

## Trilha

### Base

| Página | O que você aprende |
|---|---|
| [Começando](01-comecando.md) | Instalar, fazer requests no CRUD, ver o SQL |
| [Models e relacionamentos](02-modelos.md) | O domínio, `related_name`, `on_delete`, constraints |

### ORM

| Página | O que você aprende |
|---|---|
| [QuerySets](orm/01-querysets.md) | Avaliação preguiçosa, lookups, `values`, ordenação, JSON |
| [Q e F](orm/02-q-e-f.md) | Condições compostas, comparação entre colunas, `NULL` |
| [Relacionamentos e N+1](orm/03-relacionamentos.md) | `select_related`, `prefetch_related`, `Prefetch` |
| [Agregação](orm/04-agregacao.md) | `aggregate`, `annotate`, `GROUP BY`, somas infladas |
| [Subquery e Exists](orm/05-subquery-e-exists.md) | `OuterRef`, métricas independentes por linha |
| [Expressões e funções](orm/06-expressoes.md) | `Case/When`, `Coalesce`, `TruncMonth` |
| [Window functions](orm/07-window.md) | `Rank`, `RowNumber`, top N por grupo |
| [Managers e QuerySets próprios](orm/08-managers.md) | Reaproveitar annotations |
| [Escrita e integridade](orm/09-escrita.md) | `F()` em `update`, transações, constraints |

### Django REST Framework

| Página | O que você aprende |
|---|---|
| [Serializers](drf/01-serializers.md) | Leitura e escrita, aninhados, validação |
| [ViewSets](drf/02-viewsets.md) | O que o `ModelViewSet` faz e onde interferir |
| [Rotas e paginação](drf/03-rotas-e-paginacao.md) | `DefaultRouter`, `@action`, `page_size` |
| [Endpoints avançados](drf/04-endpoints.md) | Oito endpoints dissecados |

### Filtros

| Página | O que você aprende |
|---|---|
| [Visão geral dos filtros](filtros/README.md) | Como a URL vira `WHERE` |
| [django-filter](filtros/01-django-filter.md) | `filterset_fields`, `FilterSet`, `method` |
| [Busca e ordenação](filtros/02-busca-e-ordenacao.md) | `SearchFilter` e `OrderingFilter` |
| [Referência dos filtros](filtros/03-referencia.md) | Todos os parâmetros, com URL e ORM |

### Prática

| Página | Conteúdo |
|---|---|
| [Ferramentas](ferramentas.md) | `shell_plus`, `--print-sql`, `explain()`, contagem de queries |
| [Desafios](desafios.md) | 15 exercícios com testes |
| [Gabarito](codigo/README.md) | O código completo da solução |

## Mapa de conceitos

| Quero praticar... | Leia | Desafio |
|---|---|---|
| `select_related`, `prefetch_related` | [Relacionamentos](orm/03-relacionamentos.md) | [1](desafios.md#1-elimine-o-n1), [10](desafios.md#10-álbum-completo) |
| Filtros por URL | [django-filter](filtros/01-django-filter.md) | [2](desafios.md#2-filtros-simples), [3](desafios.md#3-filtros-por-relacionamento) |
| `Q` | [Q e F](orm/02-q-e-f.md) | [3](desafios.md#3-filtros-por-relacionamento) |
| `F` | [Q e F](orm/02-q-e-f.md), [Escrita](orm/09-escrita.md) | [6](desafios.md#6-reposição-de-estoque) |
| `Exists`, `OuterRef` | [Subquery e Exists](orm/05-subquery-e-exists.md) | [3](desafios.md#3-filtros-por-relacionamento), [14](desafios.md#14-gastos-por-cliente) |
| Serializers de leitura e escrita | [Serializers](drf/01-serializers.md) | [4](desafios.md#4-serializers-de-leitura-e-de-escrita), [7](desafios.md#7-pedido-com-itens-aninhados) |
| Transações | [Escrita](orm/09-escrita.md) | [7](desafios.md#7-pedido-com-itens-aninhados), [8](desafios.md#8-nota-média-em-dia) |
| Auto-relacionamento | [Relacionamentos](orm/03-relacionamentos.md#auto-relacionamento) | [5](desafios.md#5-erros-do-banco-viram-respostas-http), [9](desafios.md#9-árvore-de-gêneros) |
| `annotate`, `aggregate` | [Agregação](orm/04-agregacao.md) | [11](desafios.md#11-estatísticas-de-álbuns), [15](desafios.md#15-resumo-mensal) |
| `Subquery` | [Subquery e Exists](orm/05-subquery-e-exists.md) | [11](desafios.md#11-estatísticas-de-álbuns), [14](desafios.md#14-gastos-por-cliente) |
| `Window` | [Window functions](orm/07-window.md) | [12](desafios.md#12-ranking-por-formato), [13](desafios.md#13-faixas-mais-tocadas-por-álbum) |
| `Case/When`, `Coalesce` | [Expressões](orm/06-expressoes.md) | [14](desafios.md#14-gastos-por-cliente), [15](desafios.md#15-resumo-mensal) |

## Convenções

- **`# →`** mostra o resultado da linha anterior ou da própria linha. Os valores vêm do banco recém-criado; se você alterou dados, os seus serão diferentes. Para voltar ao original, veja [como recomeçar](01-comecando.md#recomeçar-do-zero).
- Os exemplos supõem o **`shell_plus`**, que já importa os models, `Q`, `F`, `Count`, `Subquery` e outros. O que ele não importa aparece com `import`.
- **O SQL está abreviado:** sem aspas, e com `lab_album.*` no lugar da lista completa de colunas.
- Os links `arquivo.py, linhas X-Y` levam ao trecho no [gabarito](codigo/README.md).

## Documentação oficial

- [Django: consultas](https://docs.djangoproject.com/en/6.1/topics/db/queries/) e [referência do QuerySet](https://docs.djangoproject.com/en/6.1/ref/models/querysets/)
- [Django REST Framework](https://www.django-rest-framework.org/)
- [django-filter](https://django-filter.readthedocs.io/en/stable/)
- [django-extensions](https://django-extensions.readthedocs.io/en/latest/)
- [IPython](https://ipython.readthedocs.io/en/stable/)

---

[Começando →](01-comecando.md)
