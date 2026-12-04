#!/usr/bin/env python3
import argparse
import hashlib
import json
import math
import subprocess
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from rasterio.io import MemoryFile

PUBLIC = Path(__file__).resolve().parents[1] / "public"


def audit_wms(layer, timestamp, presentation):
    if layer.get("timeUnavailable"):
        raise RuntimeError("No valid advertised timestamps remain for this time-enabled layer.")
    params = {
        "SERVICE": "WMS", "VERSION": "1.1.1", "REQUEST": "GetMap",
        "LAYERS": layer["id"], "STYLES": "", "SRS": "EPSG:4326",
        "BBOX": "-125,24,-66,50", "WIDTH": 256, "HEIGHT": 128,
        "FORMAT": "image/png", "TRANSPARENT": "true",
    }
    if timestamp:
        params["TIME"] = timestamp
    if presentation:
        params["LAYERS"] = ",".join(presentation["layers"])
        params["SLD_BODY"] = presentation["sld"]
    url = f"https://wfas.firenet.gov/geoserver/wms?{urllib.parse.urlencode(params)}"
    with urllib.request.urlopen(url, timeout=60) as response:
        content = response.read()
    if not content.startswith(b"\x89PNG\r\n\x1a\n"):
        raise RuntimeError(f"GetMap did not return PNG: {content[:400]!r}")
    with MemoryFile(content) as memory, memory.open() as image:
        if not (image.dataset_mask() > 0).any():
            raise RuntimeError("GetMap returned a fully transparent image.")
    return {
        "layer": layer["id"], "time": timestamp, "mode": presentation["mode"] if presentation else "default",
        "status": "ok", "sha256": hashlib.sha256(content).hexdigest(),
    }


def audit_grid(layer, timestamp):
    asset = layer["assets"][timestamp]
    path = (PUBLIC / asset).resolve()
    if not path.is_relative_to(PUBLIC):
        raise RuntimeError(f"Grid asset is outside public directory: {asset}")
    payload = json.loads(path.read_text())
    if payload["validTime"] != timestamp:
        raise RuntimeError(f"Grid validTime does not match catalog: {asset}")
    fields = ["u", "v"] if layer["visualization"] == "wind-particles" else [layer.get("field", layer["visualization"])]
    for field in fields:
        values = payload["fields"][field]["values"]
        if len(values) != payload["width"] * payload["height"]:
            raise RuntimeError(f"Invalid grid shape for {field}: {asset}")
        if not any(value is not None and math.isfinite(value) for value in values):
            raise RuntimeError(f"No data for {field}: {asset}")
    return {"layer": layer["id"], "time": timestamp, "status": "ok"}


def check(task):
    source, layer, timestamp, presentation = task
    try:
        return audit_wms(layer, timestamp, presentation) if source == "wfas" else audit_grid(layer, timestamp)
    except Exception as error:
        return {
            "source": source, "layer": layer["id"], "time": timestamp,
            "mode": presentation["mode"] if presentation else "default",
            "status": "error", "error": str(error),
        }


def main():
    parser = argparse.ArgumentParser(description="Check all published layer types and their time endpoints against real data.")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    wind_styles = json.loads(subprocess.run([
        "node", "--input-type=module", "-e",
        """
        import { readFileSync } from 'node:fs';
        import { getWindPresentation, isWindSpeed, WIND_MODES } from './src/wind-styles.js';
        const catalog = JSON.parse(readFileSync('public/catalog.json', 'utf8'));
        console.log(JSON.stringify(Object.fromEntries(catalog.layers.filter(isWindSpeed).map(layer =>
          [layer.id, WIND_MODES.map(mode => getWindPresentation(layer, mode.id))]))));
        """,
    ], cwd=PUBLIC.parent, capture_output=True, text=True, check=True).stdout)
    tasks = []
    for source, catalog_path in [
        ("wfas", PUBLIC / "catalog.json"),
        ("nomads", PUBLIC / "nomads" / "catalog.json"),
        ("urma-daily", PUBLIC / "urma-daily" / "catalog.json"),
    ]:
        catalog = json.loads(catalog_path.read_text())
        for layer in catalog["layers"]:
            times = layer["times"]
            if source != "wfas" or layer.get("timeGranularity") == "day":
                selected = times or [None]
            else:
                selected = list(dict.fromkeys([times[0], layer.get("defaultTime"), times[-1]])) if times else [None]
                selected = [time for time in selected if time is not None] or [None]
            presentations = wind_styles.get(layer["id"], [None]) if source == "wfas" else [None]
            tasks.extend((source, layer, timestamp, presentation) for timestamp in selected for presentation in presentations)
    with ThreadPoolExecutor(max_workers=3) as executor:
        results = list(executor.map(check, tasks))
    args.output.write_text(json.dumps(results, indent=2) + "\n")
    failures = [result for result in results if result["status"] != "ok"]
    for result in results:
        print(f"{result['status'].upper()} {result['layer']} {result['time'] or 'static'} {result.get('mode', '')} {result.get('error', '')}")
    print(f"Checked {len({result['layer'] for result in results})} layers, {len(results)} layer/time combinations; {len(failures)} failures.")
    if failures:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
