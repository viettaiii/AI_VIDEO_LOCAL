# Product Vision

Local AI Content Studio is a local-first desktop application that helps creators produce videos with AI-assisted
and local media processing. It is a general-purpose studio: multiple channels, each with its own style.

Principles: local-first (no paid cloud needed, no media leaves the machine without approval), human-in-the-loop
(review/approve/replace every creative asset; approved assets are never overwritten automatically), modular, and
vertical-slice delivery.

The first configured channel is **ỦA, HAY!** (future animated sitcom "XÓM ỦA, HAY!"). Its identity lives in channel
data (`Channel` records and its `notes` field), not in application code.

## Status
Implemented: channel & project management, scene editing, media import, FFmpeg slideshow rendering with progress.
Everything else (AI generation, TTS/STT, full timeline editor, MCP) is planned — see ROADMAP.md.
