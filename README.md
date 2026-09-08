# Breathe Invest — Dein persönliches Portfolio-Cockpit

Ein Investment-Tracker für Aktien, ETFs und Krypto — **eine einzige HTML-Datei**,
keine Installation, kein Server, kein Konto. Alle Daten bleiben lokal in deinem
Browser gespeichert.

![Dashboard](docs/screenshot-light.png)

## Schnellstart

1. Lade `index.html` herunter (oder klone dieses Repository).
2. Öffne die Datei per Doppelklick im Browser (Chrome, Firefox, Safari, Edge).
3. Klicke oben rechts auf **„+ Trade“** und trage deinen ersten Kauf ein — fertig.

> Tipp: Unter **⚙ Einstellungen → „Beispieldaten laden“** kannst du dir das
> Cockpit erst einmal mit einem Demo-Portfolio ansehen.

## Was das Tool kann

- **Trades nachtragen** — Kauf/Verkauf mit Menge, Preis, Gebühren, Datum, Notiz.
  Positionen, durchschnittlicher Einstand (inkl. Gebühren) und realisierte
  Gewinne werden automatisch berechnet (Durchschnittskosten-Methode).
- **Live-Kurse**
  - **Krypto**: automatisch über CoinGecko — ohne Anmeldung, ohne API-Key.
    Gängige Symbole (BTC, ETH, SOL, …) werden erkannt; für exotischere Coins
    fragt das Formular nach der CoinGecko-ID.
  - **Aktien/ETFs**: über einen kostenlosen API-Key von [finnhub.io](https://finnhub.io)
    (US-Ticker, USD → automatische EUR-Umrechnung) **oder** manuell gepflegte
    Kurse (Positionen → ⚙).
- **Stop-Loss, Buy-Zone, Take-Profit** je Position — mit visueller Zonen-Leiste
  in der Positionstabelle und Signalen auf dem Dashboard, sobald der Kurs eine
  Marke erreicht.
- **Dashboard**: Gesamtwert, investiertes Kapital, unrealisierter und
  realisierter Gewinn, 24-h-Veränderung, Portfolioverlauf (wächst mit jeder
  Kurs-Aktualisierung automatisch), Allokations-Donut und Gewinn/Verlust je
  Position — jeweils mit Tooltips und Tabellen-Ansicht.
- **Hell & Dunkel**: folgt automatisch dem System-Design, manuell umschaltbar (◐).
- **Export/Import**: komplettes Portfolio als JSON sichern und wiederherstellen
  (z. B. für Backups oder den Umzug auf einen anderen Rechner).

## Datenschutz & Grenzen

- Alle Daten liegen ausschließlich im `localStorage` deines Browsers — nichts
  wird hochgeladen. Der Browser-Verlauf/„Website-Daten löschen“ entfernt auch
  deine Portfoliodaten: **regelmäßig per Export sichern**.
- Der Portfolioverlauf entsteht aus Momentaufnahmen bei jeder
  Kurs-Aktualisierung. Je öfter du das Cockpit öffnest, desto feiner der Chart.
- Finnhub (kostenloser Plan) liefert primär US-Ticker. Für deutsche/europäische
  Titel: Kurs manuell pflegen (dauert 5 Sekunden pro Position).
- Keine Anlageberatung — das Tool rechnet, entscheiden musst du. 😉

## GitHub Pages (optional)

Du kannst das Cockpit auch über eine URL erreichbar machen:
Repository-Einstellungen → **Pages** → „Deploy from a branch“ → Branch wählen.
Danach ist es unter `https://<benutzername>.github.io/<repo>/` erreichbar —
die Daten bleiben trotzdem lokal in deinem Browser.

## Weitere Werkzeuge in diesem Repository

- [`diashow/`](diashow/) — **Hochzeits-Diashow**: chronologische Foto- und Video-Präsentation
  mit Gegenüberstellung von Braut und Bräutigam. Ebenfalls eine einzelne HTML-Datei, die
  Bilder bleiben lokal.
