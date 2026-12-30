# Siirto Claude Codeen (jp)

1. Asenna Claude Code: https://claude.com/claude-code (tai `npm install -g @anthropic-ai/claude-code`).
2. Kloonaa ja käynnistä:
   ```
   git clone https://github.com/juuusop/grail-hunter
   cd grail-hunter
   claude
   ```
   Claude lukee `CLAUDE.md`:n automaattisesti: siinä on arkkitehtuuri, workflowt ja sinun pysyvät säännöt.
3. GitHub-komennot: `gh auth login` kerran, niin Claude voi ajaa workflowt, lukea lokit ja mergetä PR:t.
4. Testit paikallisesti: `pip install -r requirements.txt pytest && pytest -q`.
   Paikallinen kone pääsee Sellpyyn ja muille alustoille suoraan (pilvisandbox ei päässyt), joten
   `python sniper.py run` toimii myös koneella.

Hyvä ensimmäinen viesti Claudelle:
> Lue CLAUDE.md ja tarkista workflowien tila (`gh run list`). Jatka kehitystä omatoimisesti.

Avoimet asiat:
- `ANTHROPIC_API_KEY` repo-secretiksi, jotta kuvahaku (vision.py) alkaa hälyttää.
- Sniperin itse-dispatchaava luuppi otettiin käyttöön 2026-12-28: kannattaa katsoa että ketju pysyy pystyssä.
