# Jobsuche bei der Bundesagentur für Arbeit

Die BA-Jobsuche ist die einzige Jobquelle (Regel `hard.source` in `CLAUDE.md`). Der **Hauptagent** arbeitet im Browser des Harness auf der öffentlichen Website: klicken, lesen, Text übernehmen. Keine internen Endpunkte, keine Umgehung von Anmeldung oder Captcha, keine Massenabfragen. Name, Kontaktdaten, Geburtsdaten, Lebenslauf und Nachweise werden nie in die Suche eingegeben.

<!-- rule: capture.verbatim -->
Werkzeuge, die Seiten nur zusammenfassen (z. B. WebFetch), liefern keinen wörtlichen Text. `ba_scrape.md`, `requirements[].evidence`, `company_facts[].evidence` und jeder Beleg in `firma.md` müssen wörtlich sein, also aus dem Seiteninhalt im Browser kopiert.

Die Selektoren unten stammen von der Website im November 2026. Wenn sich die Seite ändert, passt der Agent seinen Weg an und meldet die Abweichung.

## 1. Zur Jobsuche

1. `https://www.arbeitsagentur.de/privatpersonen` öffnen.
2. Im Kopfbereich (`bahf-header`) „Suche“ wählen → Portalsuche `https://web.arbeitsagentur.de/portal/portalsuche/`.
3. Kachel „Jobsuche“ öffnen (Link auf `https://www.arbeitsagentur.de/jobsuche`). Direkt aufrufen ist ebenso erlaubt.

## 2. Suchbereich

- `#suchbereich-tabbar-item-0` „Jobs“ für Jobs
- `#suchbereich-tabbar-item-1` „Ausbildung“ für Ausbildungsplätze **und** Praktika

## 3. Suchfelder

- `#was-input`: Beruf, Ausbildung oder Praktikum, z. B. „Fachinformatiker Systemintegration“
- `#wo-input`: Zielort (Ort oder PLZ, keine Straße)
- `#umkreis-dropdown-button`: Umkreis; erst aktiv, wenn ein Ort eingetragen ist

Umkreis:

- Vorgabe des Nutzers (`goal.radius_km` oder Ansage im Gespräch) verwenden.
- Ohne Vorgabe: „ganzer Ort“ (`#umkreis-dropdown-item-0`).
- Keine Treffer: den Nutzer fragen, ob der Umkreis leicht vergrößert werden darf. Erst nach seinem Ja erweitern, schrittweise.

## 4. Trefferliste

Beispiel-URL: `/jobsuche/suche?suchbereich=ausbildung&was=…&wo=…&umkreis=25`

1. Sortieren: `#sortierung-dropdown-button` → `#sortierung-dropdown-item-1` „Neueste Veröffentlichung“.
2. Nur bei Ausbildung: Filter `#ausbildungsart-betriebliche-ausbildung-label` „Betriebliche Ausbildung“.
3. Treffer sind `#ergebnisliste-item-N` mit Link auf `/jobsuche/jobdetail/<referenznummer>`.

Dem Nutzer eine kurze Liste zeigen: Titel, Firma, Ort, Entfernung (falls angezeigt), Beginn, Veröffentlichung, Link. Höchstens etwa zehn Treffer auf einmal. Der Nutzer wählt eine oder mehrere Stellen.

Vor dem Erfassen jede gewählte Stelle gegen das Ledger prüfen, nach dem Erfassen mit `check-duplicate` (Regel `jobs.duplicate` in `references/applications.md`). Bei `same_posting` den Nutzer warnen und fragen, ob trotzdem weiter.

<!-- rule: jobs.filter -->
Bei vielen Treffern (mehrere Suchorte, Auswahl „alle“) vor dem Erfassen filtern und die Ausschlüsse dem Nutzer mit Grund zeigen:

- anderer Beruf oder andere Fachrichtung im Titel; Titel ohne Fachrichtung nur nach Rückfrage
- Beginn nicht im Zieljahr (`goal.start`), auch „ab sofort“
- geforderter Schulabschluss über dem Profil (z. B. Abitur/Fachhochschulreife bei Mittlerer Reife): nach Rückfrage ausschließen; Anzeigen, die im Text auch den eigenen Abschluss akzeptieren, bleiben
- Duplikat der Klasse `same_posting` (Regel `jobs.duplicate` in `references/applications.md`), auch mit anderer Referenznummer oder als Partner-Listing
- abgelaufene Bewerbungsfrist
- Arbeitsweg über der Grenze aus `goal.commute` (Regel `jobs.commute`)

<!-- rule: jobs.commute -->
Steht `goal.commute` im Profil, misst `python3 tools/commute.py <profil> [<profil2>]` mit der öffentlichen Fahrplanauskunft (EFA-BW) von jedem Ort in `home_candidates` zu jedem Arbeitsort (Dienstag nach dem Fahrplanwechsel im Dezember vor dem Ausbildungsjahr, Ankunft 06:45–08:00, schnellste Verbindung in diesem Fenster) und zu jedem Ort in `extra_destinations`. Eine Stelle bleibt, wenn mindestens ein Wohnort sie in `max_minutes` erreicht und dort auch alle `extra_destinations` passen. Mit `shared_home_with` zählt nur ein Wohnort, der für beide Profile mindestens eine eigene Stelle und alle Zusatzorte einhält. Gesendete Stellen, die die Grenze reißen, werden dem Nutzer zum Rückzug vorgeschlagen (Regel `send.withdraw` in `references/applications.md`), nicht still entfernt. Die Messung braucht die Straße des Arbeitsorts; fehlt sie in der Anzeige, kommt sie mit Quelle in `locations` von `job.json` (Websuche nach Regel `hard.source`), sonst misst die Auskunft bis zur Stadtmitte und liegt oft 10–15 Minuten daneben. Steht `confirm_before_apply: true` im Profil, gilt die Messung nur als Vorschlag: Vor der Bewerbung nennt der Agent dem Nutzer Start, Zieladresse und Ankunft (Werktag, bis 08:00), der Nutzer schickt einen Screenshot der DB-Auskunft, und der Agent trägt Abfahrt, Ankunft, Dauer, Umstiege und das Datum der Bestätigung in `job_information/verbindung.md` ein. Erst danach wird die Stelle beworben. Steht `max_transfers` im Profil, ist eine bestätigte Verbindung über `max_minutes` trotzdem recht, wenn sie höchstens so viele Umstiege hat (Nutzer: lieber ein Zug und ein Bus als viele Wechsel); `job_information/verbindung.md` nennt dann Dauer und Umstiege.

Ausgeschlossene Stellen werden nicht gelöscht; schon erfasste sortiert `build_mappe.py drop <stellenordner> --reason "<Grund>"` aus (Regel `jobs.drop` in `references/applications.md`). Anzeigen ohne BA-Kontaktblock (nur Link zu Partnerseiten wie Studyflix, ausbildung.de, finest-jobs oder zur Karriereseite) bleiben in der Auswahl: Bewerbung dann über das Portal.

## 5. Rang und Ordner

Die gewählten Stellen nach Entfernung vom Suchort sortieren (01 = am nächsten). Entfernung aus der Trefferliste; fehlt sie, nach Arbeitsort schätzen und das in `job.json` (`search.distance_km: null`) offen lassen. Gleichstand: Reihenfolge der Trefferliste. Danach die Ordner anlegen (`references/applications.md`) und `search` in `job.json` füllen (Bereich, Suchbegriff, Ort, Umkreis, Sortierung, Filter, Ergebnis-URL, Rang, Entfernung).

## 6. Anzeige erfassen

<!-- rule: capture.one-tab -->
Alle gewählten Stellen **nacheinander im selben Tab** erfassen, nicht parallel und nicht durch Subagenten: Das Captcha braucht den Nutzer, und eine Lösung gilt nur in dem Tab, in dem sie eingegeben wurde. Pro Anzeige in einem Besuch Kopf, Text und Kontakt übernehmen, dann im selben Tab zur nächsten Anzeige navigieren.

### Kopfbereich

| Feld | Selektor | Ziel in `job.json` |
|---|---|---|
| Titel | `#detail-kopfbereich-titel` | `title` |
| Firma | `#detail-kopfbereich-firma` | `company` |
| Beginn | `#detail-kopfbereich-eintrittsdatum-mit-datum` | `start_text`, `start` (JJJJ-MM-TT, wenn eindeutig) |
| Veröffentlicht | `#detail-kopfbereich-veroeffentlichungsdatum` | `published.text` (sichtbar) und `published.date` (exaktes Datum aus dem `title`-Attribut) |
| Angebotsart | Kopfbereich | `offer_type` |
| Ort | `#detail-kopfbereich-arbeitsort` | `place` |
| Anstellungsart | Kopfbereich | `employment_type` |
| Ausbildungsberuf | Kopfbereich | `apprenticeship` |
| Benötigter Schulabschluss | `#detail-kopfbereich-bildungsabschluss` | `school_degree` |
| Logo | Kopfbereich | `employer.logo_url` (nur URL notieren, nicht herunterladen) |

### Inhalt

- **Stellenausschreibung:** den kompletten Textkasten wörtlich übernehmen, mit Absätzen und Aufzählungen → `ba_scrape.md` und `description`.
- **Anforderungen:** jede Anforderung mit wörtlichem Beleg in `requirements[]`; Bewertung gegen das Profil (`met`, `partial`, `not_met`, `unknown`) und Profilbeleg. Ohne Profilbeleg ist sie `unknown`, nicht `met`.
- **Arbeitsorte:** `#detail-arbeitsorte-arbeitsort-*` → `locations[]`.
- **Arbeitgeber:** Hauptsitz, Unternehmensbeschreibung, Liste „Vorteile für Mitarbeitende“, Links zu Homepage und Karriereseite → `employer`, `benefits`.
- **Fußbereich:** Referenznummer `#detail-footer-referenznummer` → `reference_number`; Hinweis „Stelle betreut durch die BA“ → `managed_by_ba`.

### Informationen zur Bewerbung

Firma, Ansprechpartner (Anrede, Name), Abteilung, Straße, Hausnummer, PLZ, Ort, Telefon, E-Mail, Bewerbungsweg (E-Mail, Post oder Arbeitgeber-Website `#detail-bewerbung-url`) und „Sonstige Angaben zur Bewerbung“ (`#detail-bewerbung-anlagen`, geforderte Unterlagen) → `contact`, `application`.

<!-- rule: capture.captcha -->
Die Kontaktdaten liegen hinter einem Captcha (`#kontaktdaten-captcha-*`):

1. Zum Captcha scrollen.
2. Den Nutzer bitten: „Bitte löse im Browser das Captcha bei <Firma>. Sag Bescheid, wenn die Kontaktdaten sichtbar sind.“
3. Erst danach weiterlesen und übernehmen. Das Captcha nie selbst lösen oder umgehen.

Erfahrung (November 2026): Eine Lösung hält in ihrem Tab für ca. 23–27 Anzeigen; danach erscheint das Captcha erneut, und der Nutzer wird wieder gebeten (bei 60 Anzeigen ca. drei Mal). Andere Tabs und Subagenten sehen weiter das Captcha.

Anzeigen ohne Kontaktblock oder mit Bewerbungsweg „Über Internetseite des Arbeitgebers“: die verlinkte Portal-/Partnerseite öffnen (höchstens zwei Klicks bis zur konkreten Anzeige, keine Formulare ausfüllen, kein Login) und wörtlich nach `job_information/portal_page.md` übernehmen (URL, Abrufdatum, Anzeigentext, Kontakt, Bewerbungsweg, Unterlagen). Fehler wie tote Links, Links auf andere Stellen oder geschlossene Stellen in `application.notes` vermerken.

<!-- rule: capture.contact -->
Regeln für den Kontakt:

- Name, Anrede und Rolle nur übernehmen, wenn sie auf der Seite stehen. `contact.source: "ba_captcha"` bzw. `"ba_page"`.
- Allgemeine Bewerbungsadresse gehört nach `application.email`, nicht in den persönlichen Kontakt.
- Straße mit Hausnummer in `contact.street` nach Regel `address.format` in `references/template.md`, auch wenn die Anzeige „Str.“ schreibt; in `ba_scrape.md` bleibt die Originalschreibweise.
- `confidence: "verified"` nur mit Name und Quell-URL, `partial` nur mit Quell-URL, sonst `unknown`.
- Anrede in `contact.salutation`: „Sehr geehrte Frau …“ / „Sehr geehrter Herr …“ nur mit belegtem Namen und belegter Anrede; sonst „Sehr geehrte Damen und Herren“.
- Fehlt ein Ansprechpartner, zuerst die Karriereseite der Firma prüfen (`company_website`). Eine allgemeine Websuche nach Kontaktdaten nur als letzter Ausweg (`web_search`), mit Quelle, und dem Nutzer sagen.
- Keine Kontaktdaten von ähnlichen Firmen übernehmen.

### Aussagen der Anzeige über die Firma

<!-- rule: capture.company-facts -->
`company_facts[]` hält bei der Erfassung fest, was die Anzeige und die dabei gelesenen Seiten über die Firma sagen: je Aussage wörtlicher Beleg, Quell-URL, Abrufdatum und `source_kind`. Die Briefe stützen sich nicht direkt darauf, sondern auf `firma.md` (Abschnitt 9); die Einträge hier sind dafür der erste Stoff.

### Entfernung zum Wohnort

`commute`: Wohnort aus dem Profil, Entfernung zum Arbeitsort (Quelle angeben, z. B. Trefferliste, wenn Such- und Wohnort gleich sind), `over_50_km`. Für den Umzugssatz der E-Mail zählt diese Entfernung nicht (Regel `email.relocation` in `references/writing.md`).

## 7. Speichern

- `job_information/ba_scrape.md` nach `assets/templates/ba_scrape.md`: alles von der Seite, menschenlesbar, wörtlich.
- `job_information/job.json` nach `assets/templates/job.json`, gültig gegen `assets/schemas/job.schema.json`.
- Was nicht auf der Seite steht, bleibt leer und wird nicht abgeleitet. Fristen nur übernehmen, wenn ein Datum ausdrücklich genannt ist.
- Offene Punkte nach Abschnitt 8 in `open_questions`.
- Danach `python3 tools/build_mappe.py ledger sync profile/<name>`: Die Stelle steht dann mit Status `captured` im Ledger (`references/applications.md`).

## 8. Offene Punkte

<!-- rule: jobs.open-questions -->
Jeder Eintrag in `open_questions` hat `question`, `severity` (`blocking`, `non_blocking`, `research_needed`), optional `impact` und einen `status`:

| `status` | Bedeutung | Pflichtfelder |
|---|---|---|
| `open` | ungeklärt | – |
| `answered` | Antwort liegt vor, ist aber noch nicht in `job.json` oder die Texte eingearbeitet | `answer`, `resolved_at` |
| `resolved` | erledigt und eingearbeitet | `answer`, `resolved_at` |
| `obsolete` | Frage hat sich erübrigt | `answer` (Grund), `resolved_at` |

- `answer` ist kurz und nennt die Fundstelle: „`ba_scrape.md`, Informationen zur Bewerbung“, „`portal_page.md`, Abschnitt Bewerbung“ oder „Nutzer am JJJJ-MM-TT“. `resolved_at` ist das Datum der Antwort (JJJJ-MM-TT).
- Fragen werden nie gelöscht. Klärt eine spätere Erfassung (Kontaktblock nach dem Captcha, Portalseite) eine Frage, bekommt sie im selben Schritt `resolved` oder `answered`.
- `validate` schlägt nur bei `severity: blocking` mit `status: open` fehl; `answered` meldet es als Hinweis. Die Übersicht `status profile/<name>` zählt die offenen blockierenden Fragen je Stelle und nennt bei `answered` das Einarbeiten als nächsten Schritt.
- Vor dem Schreiben der Texte ist keine blockierende Frage `open`, und jede Antwort ist eingearbeitet (`resolved`).

## 9. Firmenrecherche vor dem Schreiben

<!-- rule: company.research -->
Bevor für eine Stelle Texte entstehen, gibt es `job_information/firma.md` nach `assets/templates/firma.md`. Die Datei ist die einzige Grundlage für Aussagen über die Firma im Anschreiben und im Motivationsschreiben (Regel `letters.evidence` in `references/writing.md`). Sie entsteht beim Hauptagenten oder beim Recherche-Subagenten (`.claude/agents/bewerbung-recherche.md`); der Schreib-Subagent hat kein Web-Werkzeug und liest sie nur. Seiten der Firma holt `python3 tools/research.py fetch <stelle> <url>…` als Text nach `.tmp/research/`; `python3 tools/research.py verify <stelle>…` prüft, dass jeder Beleg wörtlich in einer gelesenen Quelle steht.

Quellen, in dieser Reihenfolge:

1. die Anzeige: `ba_scrape.md` und die Einträge in `company_facts[]`
2. die Portal- oder Partnerseite, falls erfasst: `portal_page.md`
3. die eigene Website der Firma: Startseite, „Über uns“, Produkte oder Leistungen, Karriere und Ausbildung. Adresse aus `employer.homepage` oder `employer.career_page`, sonst eine Websuche nach Firmenname und Ort. Wenige Seiten genügen.

Gesucht wird, was das Anschreiben braucht (Regel `letter.structure` in `references/writing.md`): was die Firma herstellt, entwickelt oder betreut; welche Technologien sie einsetzt; für welche Branchen und Kunden sie arbeitet; einzelne Produkte, Leistungen oder Projekte; womit sie im Alltag und in der Ausbildung zu tun hat; die Begriffe, mit denen die Anzeige sucht.

- Jeder Fakt steht mit wörtlichem Beleg, Quelle (URL oder Datei) und Abrufdatum da. Eine Zusammenfassung durch ein Werkzeug ist kein Beleg (Regel `capture.verbatim`).
- Nichts erfinden und nichts aus der Branche schließen. Was sich nicht belegen lässt, kommt in keinen Brief; in der Datei steht es höchstens unter „Nicht belegt“.
- Nur Anzeige, Portalseite und die eigene Website der Firma. Keine Bewertungsportale, keine Angaben von Firmen mit ähnlichem Namen.
- An die Websuche gehen nur Firmenname und Ort, nie Angaben über den Bewerber.
- Findet sich keine Website, steht das in der Datei, und das Anschreiben stützt sich auf Anzeige und Portalseite.
- Solange `firma.md` fehlt, nennt `status profile/<name>` die Recherche als nächsten Schritt, und `application` warnt.
