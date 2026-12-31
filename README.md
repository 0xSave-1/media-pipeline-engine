<p align="center">
  <h1>media-pipeline-engine</h1>
  <p>Modular Python core for short-form URL normalization, FFmpeg bitrate budgeting, automated QC gates &amp; resilient worker failover.</p>
</p>

<p align="center">
  <a href="https://github.com/0xSave-1/media-pipeline-engine/actions/workflows/ci.yml"><img src="https://github.com/0xSave-1/media-pipeline-engine/actions/workflows/ci.yml/badge.svg" alt="CI" /></a>
  <img src="https://img.shields.io/badge/python-3.11%20|%203.12-161b22?style=flat-square&logo=python&logoColor=3fb950" alt="Python" />
  <img src="https://img.shields.io/badge/code%20style-ruff-161b22?style=flat-square" alt="Ruff" />
  <img src="https://img.shields.io/badge/license-MIT-3fb950?style=flat-square" alt="MIT License" />
</p>

---

## Architecture

```mermaid
flowchart LR
    A["Incoming URL / Text"] --> B["urls.py<br/>Extract &amp; Normalize"]
    B -->|"Preserves /share/ token"| C["Redirect Resolver"]
    C --> D["encoding.py<br/>Bitrate Budget + FFmpeg Cmd"]
    D --> E["9:16 Ambient Blur<br/>+ -14 LUFS Mastering"]
    E --> F["QC Gate<br/>Luma · Sat · Bitrate · Size"]
    G["resilience.py<br/>Proxy Failover + Heartbeat"] -.-> C
    G -.-> F
```

## Why This Exists

Short-form automation pipelines break in predictable ways:
1. Mobile apps emit inconsistent URLs (`/username/reel/`, `/reels/`, `/share/<token>` redirects).
2. Re-encoded MP4s silently exceed messaging size caps (e.g. 50 MB Bot API limits) or ship too dark/washed-out.
3. Long-running async workers stall silently after local network resets (`WinError 1236 / 121`).

`media-pipeline-engine` isolates those pure, testable invariants into a small zero-secret library with unit tests and CI.

## Quickstart

```bash
pip install -e .
pytest -v
```

### CLI Usage

| Command | Example |
|---|---|
| Normalize URL | `media-pipeline normalize-url "https://www.instagram.com/share/EP3-7iLhZ"` |
| Budget bitrate | `media-pipeline bitrate --duration 120 --target-mb 32 --audio-kbps 96` |
| QC check | `media-pipeline qc-check --luma 112 --sat 0.30 --bitrate 1800 --size-mb 18.5` |

### Docker

```bash
docker build -t media-pipeline-engine .
docker run --rm media-pipeline-engine bitrate --duration 90 --target-mb 32
```

## License

MIT © 2027 [0xSave-1](https://github.com/0xSave-1)
