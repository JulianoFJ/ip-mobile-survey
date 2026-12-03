"""CLI `ipsurvey` (Typer)."""

import json
from pathlib import Path
from typing import Annotated

import typer
from pydantic import ValidationError

from ipsurvey import PIPELINE_VERSION
from ipsurvey.bootstrap import build_container
from ipsurvey.domain.capture import IngestParams
from ipsurvey.domain.errors import DataValidationError
from ipsurvey.domain.inspection import InspectionPoint

app = typer.Typer(help="Levantamento móvel de ativos de IP.", no_args_is_help=True)


@app.command()
def version() -> None:
    """Mostra a versão do pipeline."""
    typer.echo(PIPELINE_VERSION)


_PHOTO_EXT = {".jpg", ".jpeg"}


@app.command("ingerir")
def ingest(  # noqa: PLR0913 - opções da linha de comando
    entrada: Annotated[
        Path, typer.Argument(help="Vídeo 360° equirretangular ou pasta de fotos 360°", exists=True)
    ],
    *,
    saida: Annotated[Path, typer.Option(help="Pasta da execução (quadros e manifest.json)")],
    perfil: Annotated[str, typer.Option(help="Perfil de sensor (configs/sensors)")] = (
        "insta360-x3"
    ),
    gpx: Annotated[
        Path | None, typer.Option(help="Trilha GPX, se o vídeo não tem GPS embutido", exists=True)
    ] = None,
    espacamento: Annotated[float, typer.Option(help="Metros entre quadros escolhidos")] = 3.0,
    defasagem: Annotated[
        float, typer.Option(help="Segundos que o relógio do GPS está à frente do vídeo")
    ] = 0.0,
    altura_camera: Annotated[float, typer.Option(help="Altura da lente ao chão (m)")] = 1.9,
    inicio: Annotated[
        str | None, typer.Option(help="Início do vídeo em UTC (ISO 8601), se o arquivo não tem")
    ] = None,
    largura_max: Annotated[
        int | None, typer.Option(help="Reduz quadros mais largos que isso (px)")
    ] = None,
) -> None:
    """Ingere uma captura 360° e escolhe um quadro a cada N metros (ADR 0009)."""
    try:
        params = IngestParams(
            sensor_profile=perfil,
            spacing_m=espacamento,
            clock_offset_s=defasagem,
            camera_height_m=altura_camera,
            max_width=largura_max,
            media_start_utc=inicio,
        )
        use = build_container().ingest_capture
        if entrada.is_dir():
            fotos = sorted(p for p in entrada.iterdir() if p.suffix.lower() in _PHOTO_EXT)
            manifest = use.ingest_photos(fotos, params)
        else:
            manifest = use.ingest_video(entrada, saida, params, gpx_path=gpx)
    except (ValidationError, DataValidationError, KeyError) as e:
        typer.echo(f"Erro: {e}", err=True)
        raise typer.Exit(code=2) from e
    saida.mkdir(parents=True, exist_ok=True)
    (saida / "manifest.json").write_text(manifest.model_dump_json(indent=2), encoding="utf-8")
    t = manifest.trajectory
    typer.echo(
        f"{len(manifest.frames)} quadros a cada {espacamento:g} m em {t.length_m:.0f} m "
        f"({t.source}, {t.n_fixes} posições) → {saida / 'manifest.json'}"
    )
    for w in manifest.warnings:
        typer.echo(f"aviso: {w}", err=True)


@app.command("exportar-planilha")
def export_sheet(
    pontos: Annotated[Path, typer.Argument(help="JSON com a lista de pontos de IP", exists=True)],
    saida: Annotated[Path, typer.Argument(help="Arquivo .xlsx de saída")],
) -> None:
    """Gera a planilha de inspeção (colunas B–AW da aba Simulações)."""
    try:
        raw = json.loads(pontos.read_text(encoding="utf-8"))
        points = [InspectionPoint.model_validate(p) for p in raw]
        with saida.open("wb") as f:
            n = build_container().export_inspection(points, f)
    except (ValidationError, DataValidationError, json.JSONDecodeError) as e:
        typer.echo(f"Erro nos dados: {e}", err=True)
        raise typer.Exit(code=2) from e
    typer.echo(f"{n} pontos exportados para {saida}")
