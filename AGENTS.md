# Rules for agents working in ovelo-media

- This repository is public. Only finished Ovelo marketing images, videos, plans and the render tools go here. Never commit secrets, client files, personal data, lead or email lists.
- Render with `python3 tools/render.py media/<week>/plan.json` (needs `pip install playwright pillow` and `python3 -m playwright install chromium`, plus ffmpeg). Then `python3 tools/preview.py media/<week>/plan.json` and look at every preview before asking Kevin to approve.
- Style: Familjen Grotesk, black/white with the soft sand, sage and sky backgrounds, real colour photos from `library/photos/`, the ovelo ring logo. No all-caps labels, no emoji on images, no numbered markers unless the content is a real list. English only for Ovelo's own content. Never invent clients, results, reviews or statistics.
- Instagram needs JPEG images (posts 1080x1350, stories 1080x1920) and MP4 reels (1080x1920). Story text stays inside the safe area (250 px top, 300 px bottom).
- Statuses in plan.json: Planned → Approved (Kevin approved the week) → Posted (with media_id) / Failed (with error). Don't post anything that isn't Approved.
- Commit with `git -c push.negotiate=true push origin main`. No force pushes.
