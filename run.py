import argparse
import json
import sys
import time
from pathlib import Path

from seismogram_pipeline.cli.get_all_metadata import analyze_image

# Arkiverse's container runner mounts the run workspace at /work and invokes:
#   run.py --input /work/input/input.json --output /work/output/output.json
#          --output-dir /work/output/artifacts
# The staged image lives at /work/input/files/<name>, and inputs.image in
# input.json is that absolute path (a string). The defaults below mirror that
# layout relative to this file, so local testing works without arguments.
WORK_DIR = Path(__file__).resolve().parent


def parse_args():
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", default=str(WORK_DIR / "input" / "input.json"))
    ap.add_argument("--output", default=str(WORK_DIR / "output" / "output.json"))
    ap.add_argument("--output-dir", default=str(WORK_DIR / "output" / "artifacts"))
    return ap.parse_args()


def main():
    args = parse_args()

    input_payload = json.loads(Path(args.input).read_text())

    # Accept both the current string form and the older {"local_path": ...} form.
    image = input_payload["inputs"]["image"]
    image_path = Path(image["local_path"] if isinstance(image, dict) else image)

    params = input_payload.get("parameters", {})
    scale = params.get("scale", 0.25)

    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    start = time.time()
    try:
        analyze_image(str(image_path), str(out_dir), scale=scale)
        status = "success"
        error_message = ""
    except Exception as e:
        status = "failed"
        error_message = str(e)

    runtime_seconds = round(time.time() - start, 2)

    if status == "success":
        extracted_metadata = {}
        for key in ["roi", "meanlines", "intersections", "segments"]:
            path = out_dir / f"{key}.json"
            if path.exists():
                extracted_metadata[key] = json.loads(path.read_text())

        # Only declare crop images that were actually written; the arkiverse
        # output validator rejects declared paths that don't exist.
        crop_candidates = (out_dir / "segment_regions.png", out_dir / "intersections_raster.png")

        output = {
            "status": "success",
            "outputs": {
                "extracted_metadata": extracted_metadata,
                "cropped_regions": [{"path": str(p)} for p in crop_candidates if p.exists()],
            },
            "logs": "",
            "metrics": {"runtime_seconds": runtime_seconds},
        }
    else:
        output = {
            "status": "failed",
            "outputs": {},
            "logs": error_message,
            "metrics": {"runtime_seconds": runtime_seconds},
        }

    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(output, indent=2))

    # Non-zero exit so the arkiverse runner fails the Dagster op instead of
    # registering an empty result.
    if status == "failed":
        print(error_message, file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
