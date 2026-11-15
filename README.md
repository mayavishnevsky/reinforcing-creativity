# Self-Reinforcing Creativity — Project Page

Static project-page source for **Self-Reinforcing Creativity in Diffusion Generative Models**.

The repository is intentionally private and GitHub Pages should remain disabled until the public release.

## Local preview

```bash
python -m http.server 8000
```

Then open `http://localhost:8000/`.

## Rebuild media

The page keeps optimized media in the repository. To regenerate it from the verified research assets:

```bash
python scripts/build_assets.py \
  --paper-assets "$PAPER_ASSETS" \
  --slider-manifest "$ORIGINAL_SLIDER_MANIFEST" \
  --slider-manifest "$CATERPILLAR_SLIDER_MANIFEST" \
  --gallery-manifest "$GALLERY_MANIFEST"
```

`PAPER_ASSETS` must contain the four supplied figure PDFs. The two slider manifests contain the verified original five tracks and Caterpillar 38; every track has 17 frames. `GALLERY_MANIFEST` contains the five curated concepts in their diversity-aware presentation order.

## Validate

```bash
node --check assets/js/site.js
python scripts/validate_site.py
```

## Public release

Before publishing:

1. Replace the five author placeholders.
2. Replace the coming-soon project buttons with verified destinations.
3. Add the paper PDF if desired.
4. Change the repository visibility to public.
5. In **Settings → Pages**, deploy from `main` and `/(root)`.

The resulting project URL will be `https://mayavishnevsky.github.io/reinforcing-creativity/`.
