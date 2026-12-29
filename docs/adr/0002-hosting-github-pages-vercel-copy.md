# 0002. GitHub Pages is the site, Vercel is a copy

Status: accepted (Nemine, 2026-12-01)

## Decision

nextelite.no is served by GitHub Pages from this repo. `build.yml` regenerates the site, then "pages build and deployment" publishes it.

Since 2026-12-01 the Vercel project `nextelite-blog` deploys `main` to https://nextelite-blog.vercel.app as a temporary copy only. Nemine said yes on 2026-12-01.

## Why it isn't obvious

Two hosts deploy the same repo. Only GitHub Pages is nextelite.no.

## Conditions

Pointing nextelite.no DNS at Vercel needs a separate yes. Pretty URLs such as `/snake-oil` 404 on Vercel until a `vercel.json` with `cleanUrls` lands.

## Source

Nemine, 2026-12-01.
