# AlteredStudio Director

A local-first AI video production prototype for short-form, portrait-format cinematic storytelling on Apple Silicon. It explores how to coordinate story planning, reusable character references, dialogue, image-to-video generation, human review and final video exports.

## Features

- Multi-shot storyboard and Director workspace.
- Reusable cast and reference images, with shot continuity controls.
- Local voice preparation with Kokoro or macOS voices, uploaded recordings and audio approvals.
- LTX image-to-video and audio-to-video adapters, with sequential rendering.
- Take selection, review tools, imported clips, and FFmpeg-based video export with timed captions.
- Six-shot fictional sample, *The Spare Key*.

## Get started

The application lives in the [AlteredStudio-Director](AlteredStudio-Director/) directory.

1. Read [READ_FIRST.md](AlteredStudio-Director/READ_FIRST.md) and [START_HERE.md](AlteredStudio-Director/START_HERE.md).
2. Follow the setup instructions for Apple Silicon macOS and Python.
3. Launch the app using `Launch.command` and open http://127.0.0.1:8192/director.
4. Install optional AI models or voices only when needed.

Model weights, downloaded runtimes and private project media are not included. Third-party dependencies have their own licenses and requirements.

## Architecture

| File | Responsibility |
|---|---|
| studio.py | Local application and workspace |
| storyboard.py | Project records, shot continuity and settings |
| director.py | Voice approval and shot handoff |
| studio_models.py | Video-model routing |
| voice_synth.py | Local speech synthesis |
| video.py | Video processing and export |
| director.html | Director user interface |

## Evaluation and limitations

The development handoff documents integration tests for speech generation, imported clips, review workflows and exports. Parts of the MLX invocation were tested with a controlled renderer substitute. Native LTX inference, visual lip synchronization, identity retention and memory usage remain to be benchmarked on a 16 GB M3 Mac. A 1080p export does not imply native 1080p AI generation.

See [PROGRESS.md](AlteredStudio-Director/PROGRESS.md) for documented test results and known limitations.

This is an AI-assisted prototype, not a production-ready service. The project is a portfolio example of applied AI system design, multimodal workflow integration, iteration under hardware constraints and human-in-the-loop review.
