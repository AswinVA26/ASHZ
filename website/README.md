# ASHZ Website

A dependency-free static developer portal for ASHZ. It uses HTML, CSS and a small amount of vanilla JavaScript; no build step or paid service is required.

## Local preview

From the repository root, start any static file server, for example:

```powershell
python -m http.server 8000 --directory website
```

Then open http://localhost:8000.

You can also open `website/index.html` directly, though a local server is recommended for consistent browser behavior.

## Free deployment with GitHub Pages

The workflow at `.github/workflows/pages.yml` deploys the contents of this directory when changes are pushed to `main`.

1. Open the repository's **Settings → Pages**.
2. Under **Build and deployment**, select **GitHub Actions** as the source if it is not already selected.
3. Push a change under `website/` or manually run **Deploy ASHZ website** from the Actions tab.
4. After the workflow succeeds, the site should be available at:

   https://aswinva26.github.io/ASHZ/

No custom domain, paid hosting, npm install or bundler is required.

## Editing

- `index.html`: landing page
- `docs.html`: getting started and language guide
- `community.html`: contribution and community information
- `styles.css`: responsive visual system
- `app.js`: navigation, copy buttons and current year
- `assets/favicon.svg`: project favicon

The online examples are reference snippets, not an executable browser playground. ASHZ currently requires its Python-based runtime locally. Do not imply that the website runs ASHZ code in the browser.