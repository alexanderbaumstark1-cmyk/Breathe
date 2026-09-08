# Hochzeits-Diashow

Eine Foto- und Video-Präsentation für die Hochzeitsfeier — **eine einzige HTML-Datei**,
kein Server, kein Konto, **kein Upload**. Die Bilder werden direkt von deiner Festplatte
gelesen und bleiben dort.

Die Dramaturgie ist chronologisch aufgebaut: Kindheit, Jugend und Erwachsenwerden zeigen
Braut und Bräutigam **nebeneinander** (links sie, rechts er), ab dem Kennenlernen laufen
die beiden Lebenslinien zu einer zusammen. Videobotschaften lassen sich an jeder Stelle
dazwischenlegen.

## Schnellstart

1. `diashow/index.html` herunterladen und per Doppelklick im Browser öffnen
   (Chrome oder Edge empfohlen — dort merkt sich die Seite den Ordner).
2. **Ordner auswählen** klicken und den Ordner mit den Fotos wählen (oder hineinziehen).
3. Reiter **Ablauf** öffnen, Reihenfolge per Drag & Drop feinjustieren.
4. Reiter **Einstellungen**: Namen des Paares eintragen.
5. **▶ Präsentation starten** — mit `F` in den Vollbildmodus.

## Ordner vorbereiten (der halbe Aufwand)

Wenn du die Dateien so ablegst, sind Kapitel und Seite sofort richtig zugeordnet:

```
Hochzeit/
├─ Kindheit/
│  ├─ Braut/          01.jpg 02.jpg …
│  └─ Bräutigam/      01.jpg 02.jpg …
├─ Jugend/
│  ├─ Braut/  └─ Bräutigam/
├─ Erwachsen/
│  ├─ Braut/  └─ Bräutigam/
├─ Kennenlernen/      gemeinsame Fotos
├─ Gemeinsame Jahre/  Urlaube, Verlobung, Alltag
├─ JGA/
│  ├─ Braut/  └─ Bräutigam/
├─ Videobotschaften/  oma.mp4, trauzeugen.mp4 …
├─ Heute/
└─ Musik/             hintergrund.mp3
```

Gelesen wird **von innen nach außen**: der tiefste Unterordner entscheidet. Ein
Wurzelordner namens „Hochzeit 2026“ bringt also nichts durcheinander. Wer alles flach in
einen Ordner legt, benennt die Dateien einfach sprechend — `Kindheit_Braut_01.jpg`
funktioniert genauso. Alles, was sich nicht zuordnen lässt, landet im Kapitel
**Unsortiert** und geht damit nicht verloren.

Die Sortierung innerhalb eines Kapitels folgt dem Dateinamen (`01`, `02`, `10` in der
richtigen Reihenfolge). Ein Zahlenpräfix ist die einfachste Art, die Chronologie
festzulegen.

## Was das Tool kann

- **Gegenüberstellung** — Braut links, Bräutigam rechts, mit Namen darunter. Fotos
  desselben Kapitels werden automatisch der Reihe nach gepaart; pro Kapitel lässt sich das
  mit **Paare bilden** / **Einzeln** jederzeit umschalten.
- **Videos** mitten in der Show — laufen mit Ton, die Hintergrundmusik wird währenddessen
  automatisch leiser und danach wieder lauter. Optional auf eine Maximallänge kürzen.
- **Kapitel-Titelkarten** zwischen den Abschnitten, dazu eine Titel- und eine Abschlusskarte.
- **Ken-Burns-Effekt** (langsamer Zoom) und weiche Überblendungen — Dauer frei einstellbar.
- **Hintergrundmusik** aus MP3/M4A/WAV-Dateien im selben Ordner, als Playlist.
- **Storyboard** mit Drag & Drop: Reihenfolge ändern, Bilder zwischen Kapiteln schieben,
  Beschriftungen und Einzeldauern setzen, Seiten tauschen, Kapitel umbenennen oder ergänzen.
- **Gesamtlaufzeit** pro Kapitel und insgesamt — praktisch, wenn die Show in ein Zeitfenster passen muss.

### Steuerung während der Präsentation

| Taste | Wirkung |
|---|---|
| `Leertaste` | Pause / weiter |
| `→` `←` | nächstes / vorheriges Bild |
| `↓` `↑` | nächstes / vorheriges Kapitel |
| `F` | Vollbild |
| `M` | Musik stumm |
| `Esc` | beenden |

Die Maus einblenden genügt für die Bedienleiste; nach kurzer Zeit verschwindet sie wieder.

## Speichern

Gesichert werden **Ablauf, Kapitel, Beschriftungen und Einstellungen** — nie die Bilder
selbst (die wären viel zu groß fürs Browser-Speicherfach). Beim nächsten Öffnen wählst du
denselben Ordner erneut aus, und alles sitzt wieder an seinem Platz. In Chrome und Edge
passiert das sogar automatisch, sobald du den Zugriff einmal bestätigt hast.

Für Backups oder den Wechsel auf einen anderen Rechner: **Einstellungen → Projekt
exportieren**. Die JSON-Datei zusammen mit dem Bilderordner mitnehmen, drüben importieren,
Ordner wählen — fertig.

## Vor der Feier unbedingt testen

- **Am echten Gerät proben**, mit dem am Hochzeitstag präsentiert wird, und am Beamer:
  Auflösung, Lautstärke, Vollbild.
- **Videoformate**: MP4 (H.264) und WEBM laufen überall. `.MOV` vom iPhone meist auch,
  `.HEIC`-Fotos dagegen **nicht** in Chrome und Firefox — die vorher in JPG umwandeln
  (macOS: Vorschau → Exportieren; Windows: Fotos-App). Das Tool markiert solche Dateien
  mit einem Warnhinweis.
- **Großen Videos** eine Maximallänge geben (Einstellungen → *Video max.*), sonst kippt
  das Timing der Show.
- Den Laptop **am Strom** lassen und den Ruhezustand ausschalten.
- Musikrechte: Für die private Feier unkritisch, für einen späteren Upload nach YouTube
  eher nicht.

## Grenzen

- Läuft im Browser, nicht als Videodatei. Ein Export nach MP4 ist nicht eingebaut — wer
  eine Datei zum Verschicken braucht, nimmt den Bildschirm auf (z. B. mit OBS).
- Sehr große Sammlungen (weit über 1000 Fotos) machen das Storyboard träge; für die Show
  selbst ist das egal, da immer nur wenige Bilder gleichzeitig geladen sind.
- Der Ordner muss beim Präsentieren erreichbar sein — bei einer externen Festplatte also
  angesteckt bleiben.
