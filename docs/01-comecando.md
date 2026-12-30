# Começando

Nesta página você sobe o projeto, usa o CRUD e aprende a enxergar o SQL por trás de cada request.

## Instalar e rodar

```bash
poetry install
poetry run python manage.py migrate
poetry run python manage.py runserver
```

O `migrate` cria as tabelas **e** popula o banco, por meio de uma *data migration* (`lab/migrations/0002_seed_data.py`). Abra <http://127.0.0.1:8000/api/> para ver a lista de rotas.

## O que já existe

Cada model tem um `ModelViewSet` e um `ModelSerializer` com o mínimo possível:

```python
class AlbumSerializer(serializers.ModelSerializer):
    class Meta:
        model = Album
        fields = "__all__"


class AlbumViewSet(viewsets.ModelViewSet):
    queryset = Album.objects.all()
    serializer_class = serializers.AlbumSerializer
```

Isso basta para seis operações por recurso:

| Método | URL | Ação do ViewSet | Status de sucesso |
|---|---|---|---|
| `GET` | `/api/albums/` | `list` | 200 |
| `POST` | `/api/albums/` | `create` | 201 |
| `GET` | `/api/albums/1/` | `retrieve` | 200 |
| `PUT` | `/api/albums/1/` | `update` | 200 |
| `PATCH` | `/api/albums/1/` | `partial_update` | 200 |
| `DELETE` | `/api/albums/1/` | `destroy` | 204 |

Recursos: `labels`, `genres`, `tags`, `artists`, `artist-profiles`, `albums`, `tracks`, `playlists`, `playlist-tracks`, `customers`, `orders`, `order-items` e `reviews`.

A API não pede autenticação. Já o `/admin/` exige um usuário: `poetry run python manage.py createsuperuser`.

## Fazendo requests

**No navegador**, abra <http://127.0.0.1:8000/api/tags/>. O DRF mostra o JSON e um formulário para `POST`.

**Com curl** (Linux, macOS, Git Bash):

```bash
curl http://127.0.0.1:8000/api/tags/1/

curl -X POST http://127.0.0.1:8000/api/tags/ \
  -H "Content-Type: application/json" \
  -d '{"name": "Lo-fi", "slug": "lo-fi"}'
```

**No PowerShell:**

```powershell
Invoke-RestMethod http://127.0.0.1:8000/api/tags/1/

Invoke-RestMethod http://127.0.0.1:8000/api/tags/ -Method Post `
  -ContentType "application/json" -Body '{"name": "Lo-fi", "slug": "lo-fi"}'
```

### O ciclo completo

Listar devolve uma página de resultados:

```jsonc
{
  "count": 10,
  "next": null,
  "previous": null,
  "results": [
    { "id": 2, "name": "Ao Vivo", "slug": "ao-vivo" },
    { "id": 1, "name": "Clássico", "slug": "classico" }
    // ... mais 8
  ]
}
```

Criar:

```http
POST /api/tags/
Content-Type: application/json

{
  "name": "Lo-fi",
  "slug": "lo-fi"
}
```

Resposta `201`:

```jsonc
{
  "id": 11,
  "name": "Lo-fi",
  "slug": "lo-fi"
}
```

Repetir um `slug` existente é recusado antes de chegar ao banco, porque o serializer herda a regra `unique=True` do model:

```http
POST /api/tags/
Content-Type: application/json

{
  "name": "Outra",
  "slug": "classico"
}
```

Resposta `400`:

```jsonc
{
  "slug": [ "tag com este slug já existe." ]
}
```

`PATCH` altera só os campos enviados; `PUT` exige todos os obrigatórios:

```http
PATCH /api/tags/1/
Content-Type: application/json

{
  "name": "Clássico absoluto"
}
```

Resposta `200`:

```jsonc
{
  "id": 1,
  "name": "Clássico absoluto",
  "slug": "classico"
}
```

```http
PUT /api/tags/1/
Content-Type: application/json

{
  "name": "Clássico absoluto"
}
```

Resposta `400`:

```jsonc
{
  "slug": [ "Este campo é obrigatório." ]
}
```

## Vendo o SQL

`DEBUG_SQL = True` em `config/settings.py` imprime cada query no terminal do `runserver`. Abra `/api/albums/` e observe: a listagem de 20 álbuns executa **42 queries**.

Compare com a de selos, que executa 2: uma conta o total para a paginação e outra busca a página. O motivo da diferença é o problema N+1, assunto de [Relacionamentos e N+1](orm/03-relacionamentos.md) e do [primeiro desafio](desafios.md#1-elimine-o-n1).

Para explorar queries sem passar pela API, use o shell:

```bash
poetry run python manage.py shell_plus --print-sql
```

Mais opções em [Ferramentas](ferramentas.md).

## O que o CRUD não faz, de propósito

| Experimente | O que acontece | Onde resolver |
|---|---|---|
| `GET /api/albums/` | 42 queries | [Desafio 1](desafios.md#1-elimine-o-n1) |
| `GET /api/albums/?genre=rock` | O filtro é ignorado | [Desafio 2](desafios.md#2-filtros-simples) |
| `GET /api/albums/1/` | `artist` é só um número | [Desafio 4](desafios.md#4-serializers-de-leitura-e-de-escrita) |
| `PATCH /api/albums/1/` com `{"price": "-1"}` | Erro 500 (`IntegrityError`) | [Desafio 5](desafios.md#5-erros-do-banco-viram-respostas-http) |
| `DELETE /api/customers/1/` | Erro 500 (`ProtectedError`) | [Desafio 5](desafios.md#5-erros-do-banco-viram-respostas-http) |
| `POST /api/reviews/` | A nota média do álbum não muda | [Desafio 8](desafios.md#8-nota-média-em-dia) |

Nos dois erros 500 o banco continua íntegro: ele recusou a operação. O que falta é a API traduzir a recusa em uma resposta útil.

## Recomeçar do zero

Para restaurar os dados originais (apaga tudo o que houver no app `lab`):

```bash
poetry run python manage.py migrate lab zero
poetry run python manage.py migrate
```

## Veja também

- [Models e relacionamentos](02-modelos.md), para conhecer os dados
- [ViewSets](drf/02-viewsets.md), para saber o que o `ModelViewSet` faz por baixo
- Oficial: [tutorial do DRF](https://www.django-rest-framework.org/tutorial/quickstart/), [migrações de dados](https://docs.djangoproject.com/en/6.1/topics/migrations/#data-migrations)

---

[Índice](README.md) · [Models e relacionamentos →](02-modelos.md)
