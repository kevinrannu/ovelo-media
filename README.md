# ovelo-media

Public image and video files for Ovelo Agency's Instagram (@ovelo.agency). Instagram can only publish media from a public link, so finished posts live here.

- `media/launch/` – the launch posts and the founder reel
- `media/<week start date>/plan.json` – the week's plan (one item per post, carousel, reel or story, with date, time, caption and status)
- `media/<week>/*.jpg|*.mp4` – the rendered files; `preview-<date>.jpg` – a contact sheet per day for review
- `library/photos/` – photos the templates can use
- `tools/render.py` – renders a plan into images and reels; `tools/preview.py` – builds the contact sheets

Public link to a file (GitHub Pages, correct file types for Instagram): `https://kevinrannu.github.io/ovelo-media/<path>`
