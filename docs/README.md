# orthanc.sh

Static site for https://orthanc.sh: a page for the Orthanc CLI with install,
demo, and plugins, an empirical comparison (`docs/vs/`) and a wider tool
comparison with FAQ (`docs/compare/`), an interactive command reference
(`docs/docs/`), a changelog, and a security and credentials page
(`docs/security/`).

Plain HTML, CSS, and one small script. No build step and no dependencies.

## Hosting

Served by GitHub Pages from the `docs/` folder on `main` of `zaycruz/orthanc`.
Pushing to `main` publishes within a minute or two.

DNS for `orthanc.sh` lives in Cloudflare (DNS-only, not proxied, so GitHub can
manage the certificate): apex `A`/`AAAA` records point at the GitHub Pages
addresses and `www` is a `CNAME` to `zaycruz.github.io`.

## Preview locally

```sh
python3 -m http.server 8000
```

## Updating

- New release: add the entry to the Changelog section and bump the fallback version text. The version badges also refresh from the GitHub Releases API when the page loads. The changelog has six entries per page.
- Homepage counts: commands and writes come from `orthanc agent-manifest` of the release build (`commands` entries, and those with `kind` of `mutation`). Live tests come from `e2e/cases` at the release commit.
- Security page: re-check `docs/security/index.html` against `orthanc onboarding --help`, `orthanc auth --help` and `install.sh` when credential storage, network calls or the installer change.
- Every claim must match the code. Use real component names.
- Installer changes: keep the commands in sync with `README.md` in the distribution repository.

## Social preview

Every page carries Open Graph and Twitter card tags that point at `docs/assets/og.png` (1200x630). It shows the command count, write count and version, so regenerate it on each release with `scripts/make_og_image.py` and keep the `og:image:alt` text in the pages and in `scripts/generate_docs.py` in step. New hand-written pages need the same tag block; copy it from `docs/security/index.html`.

## Compare pages

`docs/vs/index.html` is the empirical comparison against Palantir MCP and pltr-cli: live latency, token cost and a capability matrix. `docs/compare/index.html` is the wider tool landscape — Orthanc, Palantir MCP, Ontology MCP, the Foundry Platform SDK, OSDK and pltr-cli — plus the FAQ. Its claims come from those projects' READMEs and Palantir's docs, checked on 2026-12-04. Re-check them before each major release.

## Analytics (not enabled)

The site has no analytics script. Options, from lightest to most detailed:

- Cloudflare Web Analytics: free, cookieless, one `<script>` tag with a site token. DNS is already in Cloudflare, but the records are DNS-only (not proxied), so use the JS snippet rather than automatic setup.
- GoatCounter: free for non-commercial use, cookieless, one `<script>` tag.
- Plausible: paid or self-hosted, cookieless, one `<script>` tag, with goals for install-command copies.

Whichever is chosen, add the script to every page's `<head>` (including the generated docs page in `scripts/generate_docs.py`) and update the security page, which says the site and installer send nothing else.
