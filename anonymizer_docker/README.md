# Anonymizer Docker: blur faces and license plates

A self-hosted, **CPU-only** service that blurs faces and license plates in a photo: Meta's **EgoBlur** detectors
(face and license plate, exported to ONNX) on ONNX Runtime behind FastAPI. It replaces the 311 app's own
`resident-anonymizer` container (`resident/docker/anonymizer`, compose profile `privacy`, todo G7.3): the code was
moved here unchanged, and the app now calls this stack.

| Container        | Image / code                                 | Role                                     |
|------------------|----------------------------------------------|------------------------------------------|
| `anonymizer-api` | `./anonymizer` (FastAPI + ONNX Runtime + OpenCV) | Detects, then applies an elliptical blur |

The photo is processed in memory and not kept.

## Models

| File (in `/srv/models/egoblur`)    | Source                          | Detects        |
|---------------------------------|---------------------------------|----------------|
| `ego_blur_face.onnx`            | EgoBlur `ego_blur_face.jit` (Gen1; or `_gen2`) | Faces          |
| `ego_blur_lp.onnx`              | EgoBlur `ego_blur_lp.jit` (Gen1; or `_gen2`)   | License plates |

Installed on 2026-12-15: the Gen1 models (Apache 2.0) from Meta's Hugging Face repository, which needs no sign-up.
They are in an older commit, because the current one holds only the README:

```bash
REV=9c0b319ad09d0346e8294d7bf569593d3ab865c0
curl -LO https://huggingface.co/projectaria/EgoBlur/resolve/$REV/ego_blur_face.zip   # 390 MB, ego_blur_face.jit
curl -LO https://huggingface.co/projectaria/EgoBlur/resolve/$REV/ego_blur_lp.zip     # 390 MB, ego_blur_lp.jit
```

The Gen2 models are only on <https://www.projectaria.com/tools/egoblur/> (e-mail form). Export with torch 2.4.1 and
torchvision 0.19.1 (the model calls `torchvision::nms`; newer torch versions export by default through the dynamo exporter, which
was not tried):

```bash
docker run --rm --user $(id -u):$(id -g) -e HOME=/tmp -v $PWD:/jit:ro -v $PWD/anonymizer/scripts:/scripts:ro \
  -v /srv/models/egoblur:/out python:3.11-slim sh -c 'pip install -q --user torch==2.4.1 torchvision==0.19.1 \
  --index-url https://download.pytorch.org/whl/cpu && pip install -q --user "onnx<1.17" "numpy<2" && \
  python /scripts/export_to_onnx.py --face-jit /jit/ego_blur_face.jit --lp-jit /jit/ego_blur_lp.jit --out-dir /out'
```

The model takes CHW float pixels in **0-255** (it normalises inside). On Meta's demo photo (one face, no car) the
face scores 0.9998. The plate model also finds false plates on the shirt: 5 at the default threshold 0.15, 2 at 0.5,
0 at 0.9 (Meta's demo uses 0.9 for both).

The models come from Meta under its own licence and are **not** in the repository or the image. Export them once:

1. Download the two TorchScript files from the EgoBlur project (<https://www.projectaria.com/tools/egoblur/>: the download asks for an e-mail address and the licence, Apache 2.0; about 400 MB each).
2. Export to ONNX (needs `torch` on the host, or a throwaway Python container):

   ```bash
   cd anonymizer/scripts
   pip install torch onnx
   python export_to_onnx.py --face-jit /path/ego_blur_face_gen2.jit \
                            --lp-jit /path/ego_blur_lp_gen2.jit --out-dir /srv/models/egoblur
   ```

The shared model folder (as `../gpt-oss-120b`) is mounted read-only (`/srv/models/egoblur:/app/models:ro`; `MODELS_DIR` for another root); new models need only a restart. With one
model the service runs that detector alone; with none it cannot start (`start_anonymizer.sh` checks first).

## Running the stack

```bash
./start_anonymizer.sh      # checks the models, docker compose up -d --build, waits for /health
./stop_anonymizer.sh       # docker compose down
```

### Base URLs

| From                                               | Base URL                     |
|----------------------------------------------------|------------------------------|
| The host machine                                   | `http://localhost:10020`     |
| Other containers on the `loveland-shared` network  | `http://anonymizer-api:8000` |

Swagger UI: <http://localhost:10020/docs>

### Configuration (environment variables)

| Variable (compose)          | Default | Purpose                                   |
|-----------------------------|---------|-------------------------------------------|
| `ANONYMIZER_THREADS`        | `4`     | ONNX Runtime intra-op threads             |
| `ANONYMIZER_FACE_THRESHOLD` | `0.15`  | Default face score threshold              |
| `ANONYMIZER_LP_THRESHOLD`   | `0.15`  | Default plate score threshold             |
| `ANONYMIZER_MAX_IMAGE_MB`   | `15`    | Largest photo accepted (413 above it)     |

A GPU is used automatically when ONNX Runtime has the CUDA provider (not in this CPU image).

## Endpoints

| Method & URI              | Input                                         | Output                                         |
|---------------------------|-----------------------------------------------|------------------------------------------------|
| `GET /health`             | –                                             | `status`, `loaded_models` (`face`, `lp`)       |
| `POST /api/v1/anonymize`  | multipart `file` (JPEG, PNG, WEBP); query `blur_faces`, `blur_plates`, `face_threshold`, `lp_threshold`, `output_format` (`jpeg`/`png`), `jpeg_quality` | The blurred image; headers `X-Faces-Blurred`, `X-Plates-Blurred`, `X-Processing-Time-Ms` |

```bash
BASE=http://localhost:10020
curl -s $BASE/health
curl -s -D - -o blurred.jpg -X POST "$BASE/api/v1/anonymize?face_threshold=0.15&lp_threshold=0.15" \
  -F file=@street.jpg
```

## React test client

```bash
cd react-client-anonymizer
./start_client.sh      # http://localhost:3020 (needs the service running)
./stop_client.sh
```

Pick a photo, set the options, "Anonymize": the original and the blurred copy side by side, with the counts.
For `npm run dev` the Vite proxy sends `/api` to `http://localhost:10020`.

## Used by

**311 Resident Services** (todo G7.3, the public copy of every photo):

| Setting               | Value                                                                     |
|-----------------------|---------------------------------------------------------------------------|
| `ANONYMIZER_ENABLED`  | `true`                                                                    |
| `ANONYMIZER_BASE_URL` | `http://anonymizer-api:8000` (container) or `http://localhost:10020` (host-run API) |
| `ANONYMIZER_FAIL_CLOSED` | `true`: no public copy while the service is down                       |
