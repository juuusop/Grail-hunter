# 🦅 Grail Hunter

Sellpy-sniperi, joka pyörii GitHub Actionsissa noin 10 minuutin välein ja kerää parhaat löydöt yhteen paikkaan:

- **[Grail Atlas](https://juuusop.github.io/Grail-hunter/)**: kaikki löydöt yhdessä paikassa kuvineen ja filttereineen, myös 🎯 Sulle -välilehti.
- **[SULLE.md](SULLE.md)** 🎯: kovimmat piecet jp:n koossa ja budjetissa, plus valmiit paketit.
- **[FINDS.md](FINDS.md)**: kaikki löydöt kuvineen, viikon parhaat ylimpänä.
- **Issue "🦅 Löydöt"**: jokainen uusi löytö kommentoidaan sinne. Paina issuessa **Subscribe**, niin GitHub-sovellus ilmoittaa puhelimeen.
- **[data/BRAND_REPORT.md](data/BRAND_REPORT.md)**: brändiraportti, eli miten Sellpy kirjoittaa kunkin brändin, montako on myynnissä ja mikä on hintataso.

Mitään avaimia ei tarvitse asettaa. Skripti lukee Sellpyn julkisen hakuavaimen Sellpyn omalta sivulta.

## Miten se löytää graileja

1. **Brändihaku palvelimella.** Kaikki brändit (`brands.yaml`) laitetaan suoraan Sellpyn hakuun filtteriksi uusimmat ensin, ja sivuja haetaan kunnes vastaan tulee jo nähty tuote. Mitään uutta ei jää väliin, vaikka brändejä olisi satoja.
2. **Pisteytys, ei hintakattoa.** `pisteet = arvioitu arvo / hinta`. Arvo lasketaan brändin `value`-luvusta, tuotetyypistä (nahkatakki ×2, takki ×1.6, kengät ×1.4 … t-paita ×0.5), kunnosta ja avainsanoista (esim. Rick Owens *geobasket* ×1.5, Margiela *tabi* ×1.6, *DRKSHDW* ×0.6). Hälytys tulee, kun pisteet ≥ 2 eli hinta on enintään puolet arvosta.
3. **Harvinaiset.** Harvinaiset brändit (CCP, Harnden, BBS, m.a+, Layer-0, Carpe Diem, Number (N)ine, Raf, CDG Homme Plus …) ja harvinaisuussanat (artisanal, runway, sample, prototype, shadow project, vanhat sesonkikoodit kuten AW04) hälyttävät jo, kun hinta on suunnilleen arvon verran.
4. **Väärin listatut.** Erilliset tekstihaut (`config.yaml` → `hunts`) etsivät tuotteita, joissa brändi on väärin tai "tuntematon", mutta tiedoissa lukee esim. *margiela*, *tabi*, *geobasket*, *hevosennahka* tai halpa *kashmir*.
5. **Hinnanpudotukset.** Kerran tunnissa koko brändilista käydään läpi. Jos hinta tippuu niin, että tuotteesta tulee diili, tulee 📉-hälytys.
6. **Roskat pois.** Lapset, hajuvedet, H&M- ja Uniqlo-kollabit, "-tyylinen" ja kopiot hylätään. Samannimiset muut merkit (Undercover-maiharit, saksalainen Undercover GmbH) estetään `brands.yaml`in `deny`-säännöillä.
   Tahra tai reikä ei piilota S/A/B-tason pieceä: se laskee arvoa ja näkyy hälytyksessä 🩹-merkinnällä.
7. **Sellpyn oma hintataso.** Jos hinta on brändin halvimmassa 25 %:ssa Sellpyssä, arvoon tulee pieni lisä.

8. **Mitattu vyötärö.** Housuissa Sellpyn mittaama vyötärö (cm) voittaa lapun koon: 66 % "sun kokoisista" oli oikeasti alle 96 cm.
9. **Ei turhaa pörinää.** Jos vanha tuote läpäisee vain siksi, että säännöt muuttuivat, se menee listalle mutta ei puhelimeen.

## 🎯 Sulle (sulle.py): piecet käyttöön, ei jälleenmyyntiin

Sniperi kysyy "onko tämä halpa?", ja siksi yli puolet hälytyksistä oli C/D-tason perusmerkkejä. Sulle kysyy **"kuinka erikoinen tämä on?"**
Se käy kerran tunnissa läpi koko miesten ja unisex-varaston jp:n koossa (noin 9 000 tuotetta) ja väliajoilla vain muuttuneet.

| Pisteet | Mistä |
|---|---|
| 14–40 | brändin taso (S/A/B/C) ± hype (`brand_guide.yaml`) |
| 0–18 | tuotetyyppi: nahkatakki ja saappaat paljon, T-paita ja kassi vähän |
| 0–20 | erikoiset sanat: avantgarde, dekonstruoitu, mohair, velour, Made in Japan, suunnittelijayhteistyö... |
| −7…+14 | kysyntä: Sellpyn ♥ verrattuna saman merkin muihin yhtä vanhoihin ja hintaisiin |
| −8…+8 | harvinaisuus: montako merkin tuotetta on sun koossa koko Sellpyssä |
| −12…+7 | hinta suhteessa arvioon |
| − | kunto, viat, tylsät sanat, epäilyttävän halvat feikkimerkit |

Yli 60 pistettä → 🎯-hälytys (oma kommentti per piece, uudestaan kun hinta laskee vähintään 10 %). **Reagoi kommenttiin 👍 tai 👎**, niin samanlaiset nousevat tai laskevat enintään 10 pistettä. Budjetti ja painot: `config.yaml` → `sulle`.

## Säätäminen (onnistuu puhelimella GitHubin editorissa)

- **Brändi lisää / pois:** `brands.yaml`. Seuraava ajo hakee uusien brändien kirjoitusasut automaattisesti.
- **Liikaa hälytyksiä jostain brändistä:** laske sen `value`a. Brändiraportti näyttää ⚠️:n, jos arvo on selvästi yli Sellpyn mediaanin.
- **Koot, hintakatto, herkkyys:** `config.yaml` → `settings` (`sizes`, `max_price`, `min_score`).
- **Ajo heti:** Actions → Sniper → Run workflow.

## Tiedostot

| | |
|---|---|
| `sniper.py` | koko logiikka (`run` ja `discover`) |
| `sulle.py` | 🎯 kovimmat piecet jp:n koossa → `SULLE.md`, `data/sulle.json` |
| `brands.yaml` | brändit, arvot, aliakset, avainsanakertoimet |
| `config.yaml` | asetukset, kategoriat, kunto, harvinaisuussanat, poissulut, tekstihaut |
| `.github/workflows/sniper.yml` | 10 min välein |
| `.github/workflows/discover.yml` | brändihaku ja -arviointi maanantaisin (ja aina kun `brands.yaml` muuttuu) |
| `tests/` | offline-testit |

Vanha FastAPI/Tauri-versio löytyy git-historiasta.

## 💰 Kate (resale.py)

Pisteet kertovat onko hinta halpa; kate kertoo jääkö rahaa käteen. Jokaiseen löytöön lasketaan
realistinen myyntihinta (mallitaulukko `resale.yaml` → Huuto.netin toteutuneet kaupat → brändiarvio),
paras myyntikanava (Grailed / Vinted / Tori) palkkioiden ja tinkimisen jälkeen, ja kate = netto − (hinta + toimitus).
Perustelut näkyvät löydön tiedoissa. Hälytykset järjestetään katteen mukaan.
Koko lista katteen mukaan: [data/PROFIT.md](data/PROFIT.md) (päivittyy päivittäin).

## Feikki- ja kuntoriski (risk.py)
Jokainen löytö saa `risk`-kentän: feikkiriski 0–100 (brändin väärennösmarkkina × tuotetyyppi × alusta × hinta/arvo × tekstivihjeet) ja kuntolipun (Sellpyn kuntoluokasta). Hälytyksissä ⚠️/🟡 feikkiriski ja 🩹 kulunut. `python risk.py report` → data/RISK.md (osuudet alustoittain, kategorioittain, brändeittäin). Painot: config.yaml `risk:`.

## 🛒 Toivelista (mikä tahansa käytetty tavara)
Kommentoi issueen **🛒 Toivelista** esim. `näyttövarsi, monitor arm` + `max 80`, niin `wishlist.py` hakee sitä tunnin välein
Torista, Huudosta, Traderasta ja Blocketista ja kommentoi uudet osumat hintoineen samaan issueen. Nykyiset osumat: [WISHLIST.md](WISHLIST.md).
