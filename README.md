# ip-mobile-survey

Plataforma de levantamento móvel de ativos de iluminação pública (Houer Consultoria e Concessões).
Recebe vídeo ou fotos 360° de câmera comum (Insta360, GoPro Max) com o GPS da câmera ou do celular,
processa em nuvem e entrega um registro por ponto de IP (planilha B–AW), com origem e confiança de cada
campo. RTK e LiDAR são opcionais ([ADR 0009](docs/adr/0009-captura-por-video-360.md)).

A **fonte de verdade técnica** é [`docs/especificacao.md`](docs/especificacao.md).

## Pré-requisitos

- [uv](https://docs.astral.sh/uv/) ≥ 0.5 (instala o Python 3.12 automaticamente)
- Docker + Docker Compose
- GNU Make

## Início rápido

```bash
make install   # dependências + hooks de pre-commit + .env
make check     # lint, tipos, arquitetura e testes
make up        # PostGIS, MinIO e Prefect locais
make api       # API em http://localhost:8000/docs
```

| Serviço | Endereço |
|---|---|
| API (OpenAPI) | http://localhost:8000/docs |
| MinIO (console) | http://localhost:9001 (minioadmin / minioadmin) |
| Prefect | http://localhost:4200 |
| PostGIS | localhost:5432 (ipsurvey / ipsurvey) |

`make help` lista todos os comandos.

## Estrutura

```
src/ipsurvey/
  domain/        entidades e algoritmos puros (sem I/O)
  application/   casos de uso e portas (interfaces)
  adapters/      implementações: fontes, storage, PostGIS, COLMAP, detector
  flows/         orquestração Prefect
  api/  cli/     entradas HTTP e linha de comando
  bootstrap.py   composição de dependências (único lugar)
```

As regras de dependência entre camadas são verificadas por `make arch` (import-linter).

## Status

Protótipo de pesquisa com demonstração web. Pronto: geometria do panorama, detecção zero-shot,
larguras da via, triangulação, cadastro BDGD e planilha B–AW. Em andamento: **fase A**, ponta a ponta
com vídeo 360° (ingestão, trajetória, postes únicos). Roadmap na §18 da
[especificação](docs/especificacao.md#18-roadmap-de-desenvolvimento).
