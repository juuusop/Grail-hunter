# Grail Hunter: ohjeet Claude Codelle

Second hand -designerskanneri jp:lle. Etsii alihinnoiteltuja ja harvinaisia designer/arkistovaatteita
Sellpystä ja muilta alustoilta, laskee katteen ja feikkiriskin, ja hälyttää GitHub-issueihin.
Kaikki ajot pyörivät GitHub Actionsissa, ei omaa palvelinta.

## jp:n pysyvät säännöt (noudata aina)

- **Kieli:** vastaa suomeksi, rennosti. Minimoi jp:n klikkailu: tee itse, älä kysele turhaan.
- **Autonominen kehitys:** kehitä skanneria jatkuvasti ilman erillistä käskyä (uudet alustat, parempi
  filtteröinti, brändilaajennukset, löytöjen laatu). Kysy vain peruuttamattomista asioista.
- **Omat PR:t saa mergetä itse** (jp:n pysyvä lupa 2026-11-12). Älä jää odottamaan jp:tä.
- **Säästä käyttöä:** pidä työ kevyenä, jos käyttöraja näyttää vähältä (tavoite: aamulla yli ~20 % jäljellä).
- **Realismi + perustelut:** jokaiselle valinnalle (brändi, filtteri, alusta, löytö) lyhyesti data ja syy:
  kysyntä, resale-hinnat, harvinaisuus, aitous, kunto, koot. Ajattele mikä oikeasti myy.
- **Ei hintakattoa:** hälytä selvistä resale-diileistä tai tosi harvinaisista kappaleista; designer-basicit
  käy jos hinta on oikea. Ei Discordia.
- **jp:n koot:** yläosat ja housut L ja isompi, vyötärö ~100 cm, kengät EU 43–45.
  Koodissa `config.yaml` → `settings.sizes` (men-int L+, wmn-int XL+, men-eu 52+, pants-inch 35–44,
  shoes-eu 43–45.5, socks 42–48; tuntemattomat koodit ja one size päästetään läpi).

## Git

- **Oletusbranch on `claude/designer-thrift-scraper-KF3Wi`** (ei main). Ajastetut workflowt pyörivät vain siinä.
  Tee työ omaan branchiin ja PR tähän branchiin.
- Botti committaa tuloksia usein (`[skip ci]`), joten `git pull --rebase` ennen pushia.
- Repo `juuusop/grail-hunter` on julkinen (jp:n toinen tili; `jpjpjpjp485` on collaborator). Ei salaisuuksia repoon.

## Rakenne

| Tiedosto | Mitä |
|---|---|
| `sniper.py` | Sellpy-sniperi (`run`, `discover`), pisteytys, koot (`size_fits`) |
| `brands.yaml` | brändit: value, aliakset, boost-avainsanat, rare, min_price |
| `brand_guide.yaml` + `build_guide.py` | brändiopas: tierit S–D, feikkiriski, mallisanat |
| `config.yaml` | asetukset, kategoriat, kunto, harvinaisuussanat, poissulut, tekstihaut, riskipainot |
| `markets.py`, `markets_eu.py` | Emmy, Tori, Huuto.net, Tradera (+ `title_size` otsikon koolle) |
| `resale.py`, `resale.yaml` | katemalli: myyntihinta, kanava (Grailed/Vinted/Tori), palkkiot |
| `comps.py` | Yahoo! Auctions JP myytyjen hinnat → `data/comps.json` (pidä muoto vakaana) |
| `risk.py` | feikki- ja kuntoriski 0–100 → `data/RISK.md` |
| `vision.py` | kuvahaku väärin listatuille (CLIP + Claude Haiku) |
| `wishlist.py`, `wishlist.yaml` | toivelista mille tahansa käytetylle tavaralle (issue #15) |
| `scan.py`, `hires.py` | syväskannaus (`data/scan.json`, ~6.5k elävää tuotetta) ja Atlaksen kuvat |
| `atlas/` | Grail Atlas -sivu (ks. `atlas/README.md`) |
| `ops/sniper_loop.sh` | sniper-luuppi yhden Actions-jobin sisällä |
| `tests/` | offline-testit: `pip install -r requirements.txt pytest && pytest -q` |

## Workflowt (.github/workflows)

| Workflow | Ajo | Mitä |
|---|---|---|
| Sniper | luuppi 10 min välein ~5 h, sitten dispatchaa itsensä; cron :07 varalla | Sellpy-hälytykset |
| Other marketplaces | :12/:42 | Emmy, Tori, Huuto, Tradera |
| Vision | :35 | väärin listatut kuvista |
| Wishlist | :27 | toivelistan osumat |
| Atlas site | :25 | rakentaa sivun → `gh-pages` |
| Atlas images | päivittäin 05:50 | kuvasheetit → orphan-branch `atlas-images` |
| Resale comps | päivittäin 05:33 | `data/PROFIT.md` |
| Deep scan | joka 2. päivä | `data/scan.json` |
| Discover brands | ma + kun brands.yaml muuttuu | `data/BRAND_REPORT.md` |
| Japan comps | su | `data/comps.json`, `COMPS.md` |
| Tests | push/PR | pytest |

GitHub kuristaa lyhyet cronit (todellisuudessa ~4–6 h välein), siksi sniper luuppaa itse.
Käsiajo: `gh workflow run sniper.yml --ref claude/designer-thrift-scraper-KF3Wi`.
Lokit: `gh run list`, `gh run view <id> --log`.

## Tulokset

- Issue #1 **🦅 Löydöt**: jokainen uusi löytö kommenttina. Issue #15 **🛒 Toivelista**.
- `FINDS.md`, `data/finds.json`, `data/markets_scan.json`, `data/PROFIT.md`, `data/RISK.md`, `WISHLIST.md`.
- Julkinen Atlas: https://juuusop.github.io/grail-hunter/ (päivittyy itsestään).
- Tila (nähdyt tuotteet) on actions/cachessa: `state-v3-*` (sniper), `markets-v2-*` (muut alustat).

## Secretit

- `GITHUB_TOKEN`: automaattinen.
- `ANTHROPIC_API_KEY`: **puuttuu vielä.** Ilman sitä vision.py ei hälytä (raaka-CLIP antaa ~0.95 kaikille).
  jp lisää: repo Settings → Secrets and variables → Actions → New secret.

## Opitut asiat (älä toista virheitä)

- **Sellpy:** Algolia-indeksi `prod_marketItem_fi_saleStartedAt_desc`, brändifacet `metadata.brand`,
  hinta `price_FI.amount` senteissä, koot tyyliin `MEN-INT-M`, `SHOES-EU-43`. Ei title-kenttää.
  Hakuavaimen scrape bundlesta voi failata → fallback-avain koodissa. 1000 osuman katto → jaa haut brändeittäin/hintahaarukoittain.
- **Brändinimet törmäävät** (Julius Zöllner, Loewe Verlag, Chloe Ting) → tarkka match + alalinjojen whitelist.
- Brändikentät (esim. ruotsin "rock" = takki) eivät saa valua tuotetekstiin.
- Tori/Huuto/Tradera: koko otsikosta `markets_eu.title_size`, muuten väärät koot menee läpi.
- **Estetyt / kielletyt:** Vinted, Depop, Vestiaire, Grailed, Zadaa, Mercari (botti-esto tai token-scrape → ei).
  eBay, Catawiki, Lauritz, Buyee, 2nd Street, Yoox 403. Ei avainten tai tokenien kaapimista.
- **Toimii Actionsista:** Yahoo! Auctions JP, Auctionet, Rakuma, ZenMarket, Kleinanzeigen, Blocket, Finn, DBA.
  Japanista ostaminen kannattaa harvoin: landed ≈ hinta × 1.4 + ~30 € toimitus.
- Huuto API: vain huutokaupat joissa bidderCount > 0 lasketaan myydyiksi → vähän dataa.
- Atlaksen filtterit, järjestys ja scroll pysyvät localStoragessa (`atlas-state-v2`); kuvien pitää olla
  teräviä (360 px WebP), ei venytettyjä thumbeja. Säilytä nämä uudelleenkirjoituksissa.
