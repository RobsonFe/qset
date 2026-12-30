# qset

Laboratório para praticar a ORM do Django e o Django REST Framework, sobre um catálogo musical com loja. SQLite local, sem Docker e sem autenticação na API.

Você recebe os models, um banco populado e um CRUD mínimo. **As views, os serializers e os filtros quem evolui é você**, com um guia, desafios testados e um gabarito para consultar.

## Começando

```bash
poetry install
poetry run python manage.py migrate     # cria as tabelas e popula o banco
poetry run python manage.py runserver   # http://127.0.0.1:8000/api/
```

Depois, siga o **[guia do laboratório](docs/README.md)**.

## O guia

| Seção | Conteúdo |
|---|---|
| [Começando](docs/01-comecando.md) | Primeiros requests e como ver o SQL |
| [Models](docs/02-modelos.md) | O domínio e os casos prontos no banco |
| [ORM](docs/README.md#orm) | De QuerySets a window functions, em nove páginas |
| [DRF](docs/README.md#django-rest-framework) | Serializers, ViewSets, rotas e endpoints avançados |
| [Filtros](docs/filtros/README.md) | django-filter, busca, ordenação e a referência completa |
| [Ferramentas](docs/ferramentas.md) | `shell_plus`, `--print-sql`, `explain()` |
| [Desafios](docs/desafios.md) | 15 exercícios com testes |
| [Gabarito](docs/codigo/README.md) | A implementação completa |

## O que há em `lab/`

| Arquivo | Papel |
|---|---|
| `models.py` | 13 models, com relações e constraints |
| `migrations/_seed_data.py` | Os dados de exemplo |
| `views.py`, `serializers.py`, `urls.py` | O CRUD mínimo, **seu ponto de partida** |
| `admin.py` | Todos os models no `/admin/` (requer `createsuperuser`) |
| `tests.py` | Testes do seed, do CRUD e do admin |

## Comandos

```bash
poetry run python manage.py shell_plus --print-sql
poetry run python manage.py test lab
poetry run python manage.py show_urls
```

Para restaurar os dados originais (apaga tudo o que houver no app `lab`):

```bash
poetry run python manage.py migrate lab zero
poetry run python manage.py migrate
```

Para silenciar o SQL no terminal, use `DEBUG_SQL = False` em `config/settings.py`.

## Licença

[MIT](LICENSE)
