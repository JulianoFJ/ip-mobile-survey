# Ingestão de vídeo 360° e quadros por distância

Código: `domain/capture/` (telemetria, trajetória, projeção, manifesto), `adapters/sources/` (MP4, CAMM, GPMF, GPX, EXIF, PyAV) e `application/use_cases/ingest_capture.py`. Decisão em [ADR 0009](../adr/0009-captura-por-video-360.md). Issues #42 e #43.

```bash
uv sync --extra video
uv run ipsurvey ingerir VIDEO.mp4 --saida execucao/ [--gpx trilha.gpx] [--perfil insta360-x3] \
    [--espacamento 3] [--defasagem 0] [--altura-camera 1.9] [--inicio 2026-12-03T14:00:00Z]
uv run ipsurvey ingerir PASTA_DE_FOTOS/ --saida execucao/ --perfil gopro-max
```

A saída é `execucao/manifest.json` (contrato `IngestManifest`) e, para vídeo, os quadros em `execucao/quadros/q<índice>.jpg`.

## Como

1. **Telemetria.** Trilha CAMM ou GPMF do próprio MP4, que já está no tempo do vídeo, ou GPX/EXIF em UTC. A trilha em UTC é levada para o tempo do vídeo pelo `creation_time` do MP4, ou por `--inicio` quando o arquivo não informa. A **defasagem de relógio** (`--defasagem`, segundos que o GPS está à frente do vídeo) é descontada nos dois casos.
2. **Descartes na leitura.** CAMM sem fixação (tipo 6, `gps_fix_type = 0`), GPMF com `GPSF < 2`, coordenada (0, 0) e ponto de GPX sem `time`. O manifesto conta quantos.
3. **Trajetória** no referencial local em metros:
   - **saltos:** fix que exigiria mais de 40 m/s em relação ao último aceito é descartado;
   - **paradas:** trecho abaixo de 0,5 m/s *e* com passo menor que 2 m não soma distância. Sem o passo mínimo, uma sequência de fotos a pé (5 m a cada 14 s, ou 0,4 m/s) seria tratada como parada;
   - **rumo:** deslocamento entre a posição 5 m antes e 5 m depois, na distância percorrida. Fica estável com o veículo parado.
4. **Escolha dos quadros:** o primeiro quadro coberto pela trilha entra; depois, o primeiro cuja distância acumulada passe a do último escolhido em `--espacamento` (com 1 µm de tolerância de arredondamento). Quadros fora do intervalo da trilha não entram, porque não se extrapola posição.
5. **Verificação da projeção:** imagem fora de 2:1 é recusada. Imagem 2:1 com as **duas lentes olho de peixe sem costura** também é recusada (`domain/capture/projection.py`). O teste procura, setor a setor, o degrau entre um anel logo dentro e um anel logo fora do círculo da lente.
6. **Decodificação única** do vídeo (PyAV), gravando só os quadros escolhidos. Cada quadro leva seu SHA-256 no manifesto.

O manifesto registra o id da execução (UUIDv7), a versão do pipeline, os hashes das entradas, os parâmetros e o hash deles, a trajetória resumida, os quadros e os avisos. Os avisos cobrem: trilha que cobre menos de 80% do vídeo, saltos descartados, resolução diferente do perfil e telemetria não prevista no perfil.

## Resultado (03/12/2026)

Ainda não há captura própria, então os dados são substitutos (ADR 0009, item 8): sequências do Panoramax remontadas em MP4 de taxa variável mais GPX por `scripts/panoramax_video.py`. Cada foto vira um quadro no instante real, e a posição de cada quadro, interpolada pela ingestão, tem de cair sobre a coordenada da própria foto.

| Teste | Resultado |
|---|---|
| `goiania-gopromax-v0`: GoPro Max no teto do carro, 120 fotos, 33 km/h de mediana | 116 quadros a 3 m em 2.036 m, 4 descartados por estarem perto demais, nenhum salto. Erro de posição quadro × foto: **0,0000 m**. Rumo pelo deslocamento × azimute do panorama: mediana de **1,6°**, p90 de 10,9°. 5,7 s no Apple M3 |
| `salvador-gear360-v0`: Gear 360 a pé | **Recusado**: as fotos estão em olho de peixe duplo, apesar de marcadas como 360° no Panoramax. 120 de 120 fotos detectadas; nenhuma das 204 fotos equirretangulares do golden foi marcada |
| Amostras da GoPro (gopro/gpmf-parser) | `max-360mode.mp4`: 211 posições GPMF a cerca de 18 Hz, DOP 1,8. `hero8.mp4`: gravada sem fixação (`GPSF = 0`) e recusada |
| Modo fotos (EXIF) no mesmo trecho de Salvador | Mesma trajetória que o caminho por GPX (674 m) |

O erro zero mostra que a cadeia de tempo está certa: `creation_time` do MP4, GPX em UTC, `pts` de taxa variável e interpolação. Ele não mede a precisão do GPS, que é a da câmera de quem gravou.

## Limitações

- **Edit lists** (`elst`) do MP4 são ignoradas. Se uma câmera atrasar a trilha de telemetria em relação ao vídeo por edit list, isso aparece como defasagem.
- O `creation_time` de muitas câmeras é hora local gravada como se fosse UTC. Com GPX, isso vira uma defasagem de horas, e o aviso de cobertura dispara. Use `--inicio` ou `--defasagem`.
- Sem RTK, a posição tem o erro do GPS de consumo (3 a 5 m). A defasagem de relógio se estima com o teste do poste isolado nos dois sentidos (§19, item 1), ainda manual.
- Nos dados públicos, as fotos estão a 5 a 17 m umas das outras: o espaçamento de 3 m só se realiza com vídeo de verdade. A X3 grava a 30 qps, o que dá cerca de 0,3 m entre quadros a 30 km/h.
