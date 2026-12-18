---
name: reel-cover
description: Create a Reel thumbnail from a video frame with a Persian headline, optional emoji or sticker. Use for کاور بساز، تیتر روی عکس، کاور ریلز.
---

Follow root AGENTS.md privacy and setup guidance. Read COVER.md. Work independently of video rendering and post captions.

1. Use the requested project and version or current edit. For a standalone video, use an unused project ID and specify the Raw filename. Resolve ambiguity before mixing unrelated videos. Run `.\reel.cmd cover demo` with the actual ID and appropriate flags. Read .editor/cache/<id>/cover/selection.json and visually inspect selection.jpg, left to right then top to bottom. Check eyes, gesture, clarity and negative space. Reject blinks, blur and distractions regardless of score. Resample with --samples 64 or refine seconds if needed.
2. Use retained speech, visible subject and the user's brief. If the topic is unclear ask for a title. Honor exact supplied wording. Otherwise write short accurate hooks in the user's language. Never invent claims. Check image/ for relevant approved assets. Respect cover preferences and avoid unrelated decorations.
3. Save UTF-8 .editor/projects/<id>/cover.json (create parent when needed, preserve prior user settings). By default prepare three distinct options, cinema with a clean headline, bold with one topical emoji and sticker with one related asset. Omit irrelevant marks. Follow requested counts or styles instead when specified. Run `.\reel.cmd cover demo --render` using the same ID.
4. Inspect the new images and square-check.jpg. Check the face, glyphs, contrast and crop. Correct issues and rerender into a new number. Show comparison and individual links, mention the preferred option and why. Never publish or change the video. For revisions keep the original selection or reselect by file and source_time from the saved JSON.
