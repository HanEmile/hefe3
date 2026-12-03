# emile.space over Gemini

`default.nix` converts the generated website HTML served by naraj into one
`index.gmi` per public page and serves it with Agate. The root page is
`gemini://emile.space/`; other pages use clean directory URLs such as
`gemini://emile.space/about/`. Hidden HTML pages remain unpublished. Referenced
main-site images keep their local paths; `img.emile.space` previews embedded as
`<img>` are mirrored below `/img/`. Assets are hard-linked when possible (copy
fallback), unreferenced media is not mirrored, and content-hashed previews are
reused from the previous generation on refresh. Full-resolution originals,
other downloads, and legacy redirect-only routes stay on HTTPS.

The converter strips scripts, styles, forms, and page chrome. Query-table group
rows become headings, with years inferred for ungrouped date tables. Each table
row uses one link labelled with its complete context (for example, the full date
and event title), and single-link list items are emitted without duplicate bullet
text. The converter validates all
internal Gemini links and rejects unconverted HTML shells. The publisher builds
beside the live capsule, swaps a symlink atomically, and retains the previous
generation so in-flight Agate requests do not lose their files. `sync.sh` in the website
project triggers an immediate refresh after deployment; a five-minute timer
also catches out-of-band website changes. Agate's generated certificate persists
under `/var/lib/agate/certificates` and uses the normal Gemini TOFU model.

## Local checks

From the repository root:

```sh
python3 ops/modules/emile-space-gemini/test-html-to-gemini.py
out=$(mktemp -d)
python3 ops/modules/emile-space-gemini/html-to-gemini.py \
  users/hanemile/emile_space/output "$out"
bash ops/modules/emile-space-gemini/check-output.sh \
  users/hanemile/emile_space/output "$out"
```

Useful direct inspection queries:

```sh
# Expected: no matches (exit status 1). Fenced source-code examples are skipped.
find -L "$out" -type f -name '*.gmi' -exec awk '
  /^```/ { fenced = !fenced; next }
  !fenced { print FILENAME ":" FNR ":" $0 }
' {} + | grep -E '<!DOCTYPE|<html|</main>|<script|javascript:|data:'

# Inspect all Gemini URLs without their labels.
grep -Rho --include='*.gmi' '^=> [^ ]*' "$out" | sort -u

# Inspect generated headings and the root capsule's links.
grep -Rhn --include='*.gmi' '^#' "$out" | head -30
grep -n '^=>' "$out/index.gmi"
```

Literal `${...}` or HTML examples inside fenced source-code excerpts are site
content, not failed evaluation. `check-output.sh` therefore targets module-owned
placeholders and HTML outside preformatted blocks instead of producing false
positives for every code snippet.

## Live checks

```sh
systemctl status agate emile-space-gemini
journalctl -u emile-space-gemini -u agate -n 50
printf 'gemini://emile.space\r\n' | \
  openssl s_client -connect emile.space:1965 -servername emile.space -quiet
```

The response must start with `20 text/gemini`. A Gemini browser such as Amfora,
Lagrange, or Kristall can open `gemini://emile.space/` directly and retain the
self-signed certificate after the first TOFU prompt.
