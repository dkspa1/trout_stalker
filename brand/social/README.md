# Social images (Dec 5, 2026)

Profile picture (Ko-fi + Facebook), Facebook cover and Ko-fi cover in the site's look
(style sheet on the design canvas). The PNGs are ready to upload.

| File | Size | Where |
|---|---|---|
| `Stocking Reports profile picture.png` | 1080×1080, circle-safe | Facebook Page + Ko-fi profile picture (recommended) |
| `Stocking Reports profile picture (lettering).png` | 1080×1080 | Alternative; unreadable at comment size |
| `Stocking Reports Facebook cover.png` | 1640×924 | Facebook Page cover. Computers show only the middle band and centre the profile picture over its bottom, so the middle is left empty; phones show the whole image |
| `Stocking Reports link preview.png` (`og.html`) | 1200×630 | Link preview; copied to `site/public/og.png`. When you replace it, bump `?v=` on og:image in `site/templates/base.html` so Facebook etc. refetch it |
| `Stocking Reports Ko-fi cover.png` | 2400×800 (3:1) | Ko-fi cover; text low and centred because Ko-fi opens partway down and trims the sides on phones |

To regenerate (e.g. a newer map): put LibreCaslonDisplay-Regular, LibreFranklin and SourceSerif4
(Google Fonts, OFL) next to `common.css` under the names it uses, then `python brand/social/render.py`.
`maine-all.svg` is drawn from the site's own map data (site/build_site.py map_shapes + maine/map.json).
