# Contributing to the Meridian site

## What's New and the release history (since 3.0.1.4)

- **What's New (`whatsnew.html`) shows exactly the newest three published releases**, each as short highlights with
  its full change list folded. When a release is published, the oldest of the three drops off by itself.
- **Nothing is lost.** Every release, those three included, is in Documentation: **Release history**
  (`history.html`). That page is separate from the home page, What's New and Showcase, and it loads its list
  (`history/index.json`) and each version (`history/<version>.json`) only when they are needed.
- **Do not edit these files by hand.** They are written by the release workflow in Clean-Meridian:
  `tools/update-website.sh` runs `tools/history.py site` and `tools/history.py publish` first (the history goes up
  before What's New changes), then `tools/whatsnew.py` (which keeps three). The history's source is
  `docs/history/releases.json` and `docs/history/notes/` in Clean-Meridian.
- **Keep the main pages light.** No release history, old notes or extra scripts on the home page, What's New or
  Showcase. Showcase is not part of this workflow and is not changed by it.
- Before and after changing any of these pages, measure the home page, What's New, Showcase and the navigation
  between them (load time and bytes) and keep the numbers with the change.
