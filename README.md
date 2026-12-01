# Įkrovimo kainos – EV charging price map (MVP)

A mobile-first website that shows electric-car charging prices across Lithuania and finds the cheapest charger nearby.

- Map: [MapLibre GL JS](https://maplibre.org) with free [OpenFreeMap](https://openfreemap.org) tiles (no API key)
- Data: Lithuania's national charging database, published as open data by [AB Via Lietuva](https://ev.vialietuva.lt/en/data-provision) (CC BY 4.0)
- Map view: 3D globe (spin, tilt and rotate with two fingers)
- Ranking: total cost = charge + trip there and back (electricity, car wear, your time) + time spent charging, from your location, a saved home or a city. "I'm parked here anyway" stops counting the charging time. Where a site has both, fast and slow charging are compared.
- Free spots: listed under the results (nearest first, up to 3 within 8 km) but not ranked, because many are for customers or residents only
- Busy times (Poland): the station card shows how busy a charger usually is by hour and weekday, built from EIPA's live point status (see below)
- Navigation: hands off to Google Maps, Waze or Apple Maps
- Car picker: connectors, charging speed and consumption from [Open EV Data](https://github.com/KilowattApp/open-ev-data) (MIT with attribution; licence in `data/OPEN-EV-DATA-LICENSE`)
- Optional sign-in with Google or Apple through Firebase Auth (off until configured)
- Languages: Lithuanian and English
- No backend, no accounts, no cookies: it's a static site

## How it works

| File | What it does |
|---|---|
| `index.html`, `style.css`, `app.js`, `i18n.js` | The website |
| `data/lt.json` | Charging locations and prices, built from Via Lietuva's data |
| `scripts/build_data.py` | Downloads Via Lietuva's DATEX II file and builds `data/lt.json` |
| `.github/workflows/update-data.yml` | Runs the build every 30 minutes and commits changes |
| `scripts/record_busy.py` | Adds each run's live status (Poland) to the busy-times history on the `busy-data` branch |
| `manifest.webmanifest`, `assets/` | Lets people add the site to their phone's home screen |

## Publish it (free, GitHub Pages)

1. Push this folder to a GitHub repository.
2. In the repository: **Settings → Pages → Build and deployment → Source: Deploy from a branch**, branch `main`, folder `/ (root)`. Save.
3. **Settings → Actions → General → Workflow permissions**: choose **Read and write permissions** so the data job can commit.
4. **Actions → Update charging data → Run workflow** once to check it works.
5. The site appears at `https://<your-user>.github.io/<repository>/` after a minute or two.

A custom domain (for example a `.lt` name) can be added later under **Settings → Pages → Custom domain**.

## Turn on sign-in (Google / Apple)

1. Create a free project at [console.firebase.google.com](https://console.firebase.google.com) and add a **Web app**. Copy its config object.
2. **Authentication → Sign-in method**: enable **Google**. For **Apple**, a paid Apple Developer account is needed.
3. **Authentication → Settings → Authorized domains**: add `andziemelis.github.io` (and your own domain later).
4. Paste the config into `FIREBASE_CONFIG` at the top of `app.js`. The sign-in buttons then appear on the welcome screen.

Sign-in is optional: people can always continue without an account.

## Busy times (Poland)

Every data run, `build_pl.py` counts how many working points are in use at each Polish location (only networks that reported a status change in the last 24 hours count, as most report only on change). `record_busy.py` adds that to a running average for each hour of the week and writes `busy-pl.json` to the `busy-data` branch, which the bot force-pushes as a single commit so it doesn't fill the repository. The website reads it from `raw.githubusercontent.com` when a Polish station is opened. The bot is scheduled every 30 minutes but GitHub runs it about once an hour, so each hour of the week gets roughly one sample a week. Each hour is therefore shown pooled with the hours either side (weights 1-2-1) once those three have 6 samples between them, about 3 weeks after collection starts.

EIPA's documentation lists the status values only as 0/1. The importer reads `status = 1` as free; if that were the wrong way round, most of Poland would look busy, and `record_busy.py` refuses to record when more than 60% of points look in use (see the workflow log). Lithuania has no busy times yet: Via Lietuva's live status feed is offline.

## Update the car list

```bash
python scripts/build_cars.py path/to/open-ev-data/data/ev-data.json
```

## Update the data by hand

```bash
python scripts/build_data.py              # download the latest data
python scripts/build_data.py file.xml     # or use a file you saved
```

Requires Python 3.9+ and no extra packages.

## Known limits

- The data has no station names, so locations are described by the nearest town.
- Where a location lists several tariffs, the lowest is shown; the real price depends on charger, payment method or membership.
- Public and semi-public chargers are mixed in the data, so some cheap or free spots may be customer-only.
- Busy times exist only for Poland, and only for networks that report live status to EIPA. Lithuania's will follow when Via Lietuva's live status feed is back online. Until then the station card estimates from the number of charging points.
- OpenFreeMap is a free public service with no guarantees. If it ever changes, switch `MAP_STYLE` in `app.js` to another MapLibre style (for example MapTiler).

## Credits

Charging data © AB Via Lietuva, CC BY 4.0 (grouped by location, prices simplified). Map data © OpenStreetMap contributors, tiles by OpenFreeMap / OpenMapTiles.
