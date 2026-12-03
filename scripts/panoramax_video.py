"""Remonta um trecho de sequência do Panoramax em vídeo MP4 + GPX ("vídeo reconstituído").

    uv run --extra video python scripts/panoramax_video.py \
        4c42bdcd-d25c-485f-bbe2-f2f27f57c7a3 --nome salvador-gear360-v0 --inicio 1 --n 120

Serve para testar o caminho de vídeo da ingestão (ADR 0009) sem a câmera: cada foto vira um
quadro no instante real em que foi tirada (vídeo de taxa variável), e a posição de cada foto
vai para um GPX à parte, como faria um celular gravando a trilha. O início do vídeo em UTC
fica no `creation_time` do MP4.

Grava em data/golden/<nome>/ (fotos, MP4, GPX) e o manifesto benchmarks/golden/<nome>.yaml.
As imagens são CC BY-SA 4.0: a atribuição vai no manifesto.
"""

from __future__ import annotations

import argparse
import hashlib
import sys
import time
from datetime import UTC, datetime
from fractions import Fraction
from pathlib import Path

import av
import httpx
import yaml
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from ipsurvey.adapters.sources.gpx import write_gpx  # noqa: E402

API = "https://api.panoramax.xyz/api"


def _items(c: httpx.Client, collection: str) -> list[dict]:
    out: list[dict] = []
    url: str | None = f"{API}/collections/{collection}/items"
    params: dict | None = {"limit": 500}
    while url:
        r = c.get(url, params=params).json()
        params = None
        out += r["features"]
        url = next((link["href"] for link in r["links"] if link["rel"] == "next"), None)
    return sorted(out, key=lambda f: f["properties"]["geovisio:rank_in_collection"])


def _download(c: httpx.Client, url: str, dest: Path) -> None:
    if dest.exists():
        return
    tmp = dest.with_suffix(".part")
    with c.stream("GET", url) as r:
        r.raise_for_status()
        with tmp.open("wb") as f:
            for chunk in r.iter_bytes(1 << 20):
                f.write(chunk)
    tmp.replace(dest)


def _encoder() -> str:
    for name in ("libx264", "h264_videotoolbox", "mpeg4"):
        try:
            av.codec.Codec(name, "w")
            return name
        except av.codec.codec.UnknownCodecError:  # type: ignore[attr-defined]
            continue
    msg = "nenhum codificador de vídeo disponível"
    raise RuntimeError(msg)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("collection")
    ap.add_argument("--nome", required=True)
    ap.add_argument("--inicio", type=int, default=1, help="primeira posição (1 = início)")
    ap.add_argument("--n", type=int, default=120, help="quantas fotos")
    ap.add_argument("--largura", type=int, default=3840, help="largura do vídeo (px)")
    args = ap.parse_args()

    out = ROOT / "data/golden" / args.nome
    fotos = out / "fotos"
    fotos.mkdir(parents=True, exist_ok=True)
    with httpx.Client(headers={"User-Agent": "ip-mobile-survey/video"}, timeout=120) as c:
        col = c.get(f"{API}/collections/{args.collection}").json()
        todos = _items(c, args.collection)
        sel = todos[args.inicio - 1 : args.inicio - 1 + args.n]
        itens = []
        for k, f in enumerate(sel):
            p = f["properties"]
            dest = fotos / f"{k:04d}_{f['id'][:8]}.jpg"
            _download(c, f["assets"]["hd"]["href"], dest)
            lon, lat = f["geometry"]["coordinates"]
            itens.append(
                {
                    "file": f"fotos/{dest.name}",
                    "id": f["id"],
                    "rank": p["geovisio:rank_in_collection"],
                    "datetime": p["datetime"],
                    "lat": round(lat, 8),
                    "lon": round(lon, 8),
                    "heading_deg": p.get("view:azimuth"),
                    "sha256": hashlib.sha256(dest.read_bytes()).hexdigest(),
                    "bytes": dest.stat().st_size,
                }
            )
            print(f"{k + 1}/{len(sel)} {dest.name}", flush=True)
            time.sleep(0.05)

    times = [datetime.fromisoformat(i["datetime"]).astimezone(UTC) for i in itens]
    t0 = times[0]
    gpx = out / f"{args.nome}.gpx"
    write_gpx(gpx, [(t, i["lat"], i["lon"], None) for t, i in zip(times, itens, strict=True)])

    mp4 = out / f"{args.nome}.mp4"
    enc = _encoder()
    first = Image.open(out / itens[0]["file"])
    w = args.largura
    h = round(first.height * w / first.width / 2) * 2
    with av.open(str(mp4), "w", options={"movflags": "+faststart"}) as cont:
        cont.metadata["creation_time"] = t0.isoformat().replace("+00:00", "Z")
        s = cont.add_stream(enc, rate=30)
        s.width, s.height, s.pix_fmt = w, h, "yuv420p"
        s.time_base = Fraction(1, 1000)
        s.codec_context.time_base = Fraction(1, 1000)
        if enc == "libx264":
            s.options = {"crf": "18", "preset": "medium"}
        for t, i in zip(times, itens, strict=True):
            img = Image.open(out / i["file"]).convert("RGB")
            img = img.resize((w, h), Image.Resampling.LANCZOS)
            frame = av.VideoFrame.from_image(img)
            frame.pts = round((t - t0).total_seconds() * 1000)
            frame.time_base = Fraction(1, 1000)
            for pkt in s.encode(frame):
                cont.mux(pkt)
        for pkt in s.encode():
            cont.mux(pkt)

    io = sel[0]["properties"].get("pers:interior_orientation", {})
    man = {
        "name": args.nome,
        "description": (
            "Vídeo reconstituído a partir de fotos 360° do Panoramax: um quadro por foto, no "
            "instante real, com a trilha num GPX à parte. Testa o caminho de vídeo da ingestão "
            "(ADR 0009) sem a câmera própria. Sem rótulos."
        ),
        "source": f"Panoramax, coleção {args.collection} ({col.get('title', '')})",
        "license": "CC-BY-SA-4.0",
        "attribution": (
            f"Imagens © {sel[0]['properties'].get('geovisio:producer')} / contribuidores do "
            "Panoramax, licença CC BY-SA 4.0"
        ),
        "camera": f"{io.get('camera_manufacturer', '')} {io.get('camera_model', '')}".strip(),
        "retrieved": time.strftime("%Y-%m-%d"),
        "local_dir": f"data/golden/{args.nome}",
        "video": {
            "file": mp4.name,
            "encoder": enc,
            "width": w,
            "height": h,
            "start_utc": t0.isoformat(),
            "sha256": hashlib.sha256(mp4.read_bytes()).hexdigest(),
        },
        "gpx": {"file": gpx.name, "sha256": hashlib.sha256(gpx.read_bytes()).hexdigest()},
        "items": itens,
    }
    (ROOT / "benchmarks/golden" / f"{args.nome}.yaml").write_text(
        "# Gerado por scripts/panoramax_video.py\n"
        + yaml.safe_dump(man, allow_unicode=True, sort_keys=False, width=110),
        "utf-8",
    )
    print(f"{mp4} ({len(itens)} quadros, {enc}), {gpx}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
