---
name: reel-edit
description: Guide Codex through local Windows Reel Kit projects, Farsi transcription review, custom styles, versioned preview and delivery.
---

# Runbook

Work in the kit root. All commands are for the agent to execute, not for a beginner to type. Use PowerShell, UTF-8 JSON, quoted paths. Read README.md and AGENTS.md. Keep the starter folder structure intact. Use safe ASCII project IDs, never derive commands from media names.

## Setup and resume
1. Inspect Raw, Reference, Music, free disk, OS, CPU, GPU and memory. If no inputs exist, say where to add files and wait. On Windows x64 use Get-CimInstance for OS/CPU/video and Get-PSDrive. Mention download size may be large. Keep at least 5 GB free plus media space. No setup on a simple greeting.
2. For existing installs run .\reel.cmd doctor and .\reel.cmd status. Otherwise run .\setup.ps1 -Speech for Whisper or .\setup.ps1 for manual/cuts only. Respect system approvals. If scripts are blocked, verify the script content and use a signed or permitted local execution route. Never relax system security, disable TLS or install system-wide tools. For certificate errors check date, network and trust store, retry with a trusted connection. If a valid user-provided local cache exists, UV_OFFLINE=1 can be set for that process. If interrupted rerun setup. First ASR run downloads the official model. Do not accept untrusted model weights.
3. For a fresh project run .\reel.cmd new reel-01 with an unused ID. Use .editor/projects/reel-01/project.json to select exact filenames in narrative order. If the project was created before importing files, refresh the files array. Ask if independent videos vs alternate takes is ambiguous. Use separate projects for distinct reels. Show .\reel.cmd settings reel-01. Presets and overrides are described in README. If a preset is explicitly chosen, clear only conflicting overrides with the user's intent in mind.
4. Resume from files on disk. Existing plan.json is never automatically replaced. When reanalysis is needed, preserve the old plan and create a fresh ID. Audio-only settings can reuse cached imagery. If interrupted, preserve earlier output and rename any partial cache file to an unused backup name before retrying.

## No reference
Use reel.cmd settings before proposing edits. With source_color true, let the renderer handle signal conversion. Avoid creative filters and per-cut zoom overrides. Compare skin and brightness in the raw and preview using the same player. Check HDR separately. Never promise an exact HDR match on an SDR screen.

## Reference
Run .\reel.cmd reference reel-01 when requested. Review the contact sheets and reference.json. Examine frames on both sides of scene candidates with FFmpeg using the executable located by imageio_ffmpeg.get_ffmpeg_exe() in the local environment. Inspect rapid transitions, on-screen text, safe area, pacing, opening, color, zoom, silences and rhythm. Exclude recording UI. Avoid reproducing music or copying assets. Separate estimates from observations. Write a project STYLE.md with findings and propose settings. Wait for confirmation, then set project overrides and preset custom. Only if the user requests reuse, store generic style settings in .editor/config/custom.json without filenames or identifying content.

## Analyze and propose
Run .\reel.cmd analyze reel-01. For clean cuts or user-supplied timestamps without speech recognition run .\reel.cmd analyze reel-01 --manual. The generated plan.json holds per-file words (seconds in original source) and the ordered retained clips [{file,start,end,zoom?}]. Don't change sources. In manual mode use clean or provide time-aligned words. Read cached ASR from .editor/cache/<id> if needed. Review uncertain names, repeated tokens, partial starts, code-switching, sentence meaning and breaths against the audio. Whisper is fallible. Fix text, maintain monotonic times. Never invent missing words. Split or reorder clips only when warranted, retaining context and natural breathing room. Each cut uses the next zoom value unless explicitly overridden. Only use speed changes requested by the user or disclosed in the proposal. Estimate duration as sum of retained seconds divided by speed.
Before approval follow .agents/skills/reel-visuals/SKILL.md. Include any proposed graphics with edit times. For optional SVG use setup.ps1 -Vectors. Show the proposed transcript, edits, assumptions, music and length. Stop for approval. For clean mode show the proposed cuts. For revisions keep an approved snapshot in Out and back up the plan before modifying it. A clear request for a specific preview revision authorizes that change only.

## Deliver
After approval use .\reel.cmd preview reel-01 --approved. Review qa.json and actual output at cuts, beginning and end, check RTL shaping, safe area, voice clarity, sync, speed and possible clipping. If warnings remain, state them. Provide the newest Out/<id>/vNNN/preview.mp4 and subtitles.srt. Stop and wait. Never call it final. Only following an explicit final request for a reviewed preview run .\reel.cmd final reel-01 --approved. Verify the file. Compare versions via settings.json, plan.json and qa.json. Restore with .\reel.cmd restore reel-01 --version v001 --approved only when requested. That restores project settings and plan, not original media. Previous output folders are preserved.
If a feature isn't part of the engine, explain that and propose a scoped change. No automatic visual assets from Assets, no unrequested redistribution.

