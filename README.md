# Daikin Wärmepumpe Add-On für Home Assistant

Zusatzfunktionen für eine Daikin-Wärmepumpe, die schon in Home Assistant eingebunden ist. Getestet mit Home Assistant 2026.10.4 und 2026.12.4.

![Die Geräteseiten mit allen Einstellungen (Beispieldaten)](docs/vorschau.png)

- **Warmwasser nachladen:** lädt zum wärmsten Zeitpunkt des Tages oder zur PV-Spitze nach, wenn das Wasser zu weit unter Soll liegt
- **Heizstab Automatik:** heizt in einem wählbaren Zeitraum des Jahres mit PV-Überschuss
- **Takterkennung:** zählt die Verdichterstarts, meldet Takten und schaltet auf Wunsch für eine Weile in Bereitschaft
- **WP Sperre:** sperrt die Wärmepumpe über den Kontakt des Raumthermostats
- **Kühlbetrieb:** kühlt an heißen Tagen und stoppt, bevor Kondenswasser entsteht
- **Arbeitszahl:** Verhältnis von Wärme zu Strom je Tag, Monat und Jahr, getrennt nach Heizen, Warmwasser und Kühlen
- **Abtaudiagnose:** zeigt live, wo die Wärmepumpe im Abtaudiagramm steht, und markiert jeden Abtauvorgang
- **Abtaubild:** nimmt beim Abtauen ein Kamerabild auf, schickt es aufs Handy und behält die letzten 15
- **Karten fürs Dashboard:** Einstellungen jeder Funktion, Raumklima mit Taupunktreserve und Warmwasser mit Tagesverlauf

Jede Funktion lässt sich einzeln ausschalten. Benötigt Home Assistant 2026.10 oder neuer.

## Installation

### Über den Marketplace

1. **Einstellungen > Marketplace** öffnen und oben rechts **Über Link hinzufügen** wählen.
2. `https://github.com/Kai71191/Daikin-Waermepumpe-Add-On` einfügen und hinzufügen.
3. „Daikin Wärmepumpe Add-On“ installieren und Home Assistant neu starten.
4. **Einstellungen > Geräte & Dienste > Integration hinzufügen** öffnen und „Daikin Wärmepumpe Add-On“ auswählen.
5. Entitäten prüfen oder wählen. Eindeutig erkannte sind vorausgefüllt.

In Home Assistant 2026.10 heißt der Marketplace noch HACS.

### Von Hand

Den Ordner `custom_components/daikin_waermepumpe_addon` nach `/config/custom_components/` kopieren und Home Assistant neu starten, dann weiter mit Schritt 4.

### Vorhandene Automationen ablösen

Eigene Automationen für Heizstab, Sperre, Kühlen, Nachladen, Takten und Abtaumeldung vorher ausschalten. Sonst schalten beide dieselben Geräte oder du bekommst Meldungen doppelt.

## Bedienung

**Einstellungen > Geräte & Dienste > Daikin Wärmepumpe Add-On** öffnen und eines der Geräte antippen. Änderungen gelten sofort. Die zugeordneten Entitäten, zum Beispiel den Schalter des Heizstabs, änderst du über das Zahnrad unter „Entitäten zuordnen“. Nach einem Update sind dort neue Felder vorausgefüllt, wenn die passende Entität erkannt wird. Mit „OK“ übernehmen.

## Warmwasser nachladen

Kurz nach Mitternacht wird aus der Stundenvorhersage die wärmste Stunde zwischen „Nachladen frühestens“ und „Nachladen spätestens“ bestimmt. Bis dahin wird sie stündlich aufgefrischt und kann sich noch verschieben. Zu dieser Stunde wird geprüft: Liegt das Wasser mindestens „Nachladen unter Soll“ unter dem Soll, startet die Warmwasserbereitung der Wärmepumpe.

| Einstellung | Vorgabe | Bedeutung |
| --- | --- | --- |
| Nachladen wärmster Tageszeitpunkt | Ein | Schaltet die Funktion ein oder aus |
| Soll der Wärmepumpe | wie in der Wärmepumpe | Ändert das Warmwasser-Soll der Wärmepumpe |
| Nachladen unter Soll | 3 K | Ab diesem Abstand zum Soll wird nachgeladen |
| Nachladen frühestens / spätestens | 11:00 / 17:00 | Nur in diesem Fenster wird die wärmste Stunde gesucht |
| PV-Spitze bevorzugen | Ein | Lädt zur vorhergesagten PV-Spitze statt zur wärmsten Stunde, wenn es dann warm genug ist |
| PV-Spitze darf kälter sein um | 2 K | So viel kälter als zur wärmsten Stunde darf es zur PV-Spitze sein |
| Außentemperatur abgleichen | Ein | Vergleicht zur geplanten Zeit die gemessene mit der erwarteten Temperatur |
| Abgleich ± | 2 K | So weit darf es draußen kälter sein als erwartet |
| Früher, wenn schon warm genug | Ein | Startet schon vor der geplanten Zeit, sobald die vorhergesagte Temperatur gemessen wird, frühestens ab „Nachladen frühestens“ |
| Auch nachladen, wenn kälter | Ein | Bleibt es kälter als erwartet, wird trotzdem nachgeladen, sobald die Temperatur wieder fällt oder das Fenster fast vorbei ist. Aus: Dann wird an diesem Tag nicht nachgeladen |
| Nachladen auch im Heizstab-Zeitraum | Ein | Die Wärmepumpe springt ein, wenn der Heizstab nicht läuft. Aus: Im Zeitraum heizt nur der Heizstab, und die Wärmepumpe nach ihrem eigenen Programm |

- „Wärmster Zeitpunkt laut Vorhersage“ und „Erwartete Außentemperatur“ zeigen, wann und wie warm es voraussichtlich wird.
- **PV-Spitze:** Nötig ist unter „Entitäten zuordnen“ die „PV-Spitze heute“, also eine Entität mit der Uhrzeit der höchsten PV-Prognose, zum Beispiel `sensor.power_highest_peak_time_today` von Forecast.Solar. Genommen wird sie nur, wenn sie zwischen „Nachladen frühestens“ und „Nachladen spätestens“ liegt und es dann nicht zu kalt ist. Sonst bleibt es bei der wärmsten Stunde. „Geplantes Nachladen“ zeigt, was gilt.
- Ist die PV-Spitze geplant, wird nicht vorzeitig gestartet. Der Abgleich gilt mit der Temperatur, die für diese Uhrzeit vorhergesagt ist.
- Bekannt ist nur die Uhrzeit der PV-Spitze, nicht die Leistung. An trüben Tagen wird deshalb auch zur PV-Spitze geladen.
- Die Einstellungen zur Außentemperatur erscheinen nur, wenn unter „Entitäten zuordnen“ eine Außentemperatur gewählt ist.
- Nachgeladen wird höchstens einmal am Tag, und immer nur, wenn das Wasser weit genug unter dem Soll liegt.
- **Abgleich:** Ist es zur geplanten Zeit kälter als erwartet, wird gewartet, bis die Temperatur im Bereich liegt. Als wieder fallend gilt sie nach 0,5 Grad, als fast vorbei das Fenster 10 Minuten vor „Nachladen spätestens“.
- Läuft der Heizstab zur geplanten Zeit, wird gewartet. Hört er vor „Nachladen spätestens“ auf und das Wasser ist noch zu kalt, startet die Wärmepumpe.
- Ohne Vorhersage wird zur Mitte des Fensters geprüft.
- „Warmwasser Ist“ zeigt die aktuelle Temperatur im Speicher.
- Die Sperre ändert daran nichts, geprüft wird auch während einer Sperre.

### Warmwasser-Karte

```yaml
type: custom:daikin-warmwasser-card
titel: Warmwasser   # optional
verlauf: true       # Tagesverlauf mit Vorhersage und Messung
werte: true         # die beiden Bedingungen
```

![Warmwasser-Karte in drei Situationen (Beispieldaten)](docs/warmwasser.png)

![Mit PV-Spitze: geplant, zu kalt und erledigt (Beispieldaten)](docs/warmwasser-pv.png)

Grün ist der Bereich, in dem nachgeladen wird: vor der geplanten Zeit ab der vorhergesagten Temperatur, danach schon ab dem Abgleich. Die gemessene Kurve stammt aus der Aufzeichnung von Home Assistant, gespeichert wird dafür nichts zusätzlich.

## Heizstab Automatik

Der Heizstab geht an, wenn alle Bedingungen „Ein“ für die Dauer der Wartezeit erfüllt sind. Er geht aus, wenn das Wasser heiß genug ist oder wenn Strom aus dem Netz bezogen wird und der Akku zu leer ist.

| Einstellung | Vorgabe | Bedeutung |
| --- | --- | --- |
| Aktiv | Ein | Schaltet die Funktion ein oder aus |
| Nur im Zeitraum heizen | Ein | Aus: Der Heizstab darf das ganze Jahr laufen |
| Zeitraum Anfang / Ende (Tag und Monat) | 1. Mai / 30. September | Gilt jedes Jahr, beide Tage zählen mit. Der Zeitraum darf über den Jahreswechsel gehen |
| Ein: Wasser unter | 47 °C | |
| Ein: Einspeisung ab | 2500 W | |
| Ein: Akku ab | 50 % | |
| Aus: Wasser ab | 55 °C | Gilt auch außerhalb des Zeitraums, solange die Automatik an ist |
| Aus: Netzbezug über / und Akku unter | 100 W / 30 % | Beides muss zutreffen |
| Akkustand beachten | Ein | Aus: Es zählen nur Einspeisung und Netzbezug |
| Wartezeit | 30 s | Für Einspeisung und Netzbezug |
| WP-Soll im Zeitraum absenken | Aus | Senkt das Soll der Wärmepumpe im Zeitraum auf „WP-Soll im Zeitraum“ und stellt es danach zurück |

- Von Hand ausgeschaltet, wartet die Automatik eine Stunde.
- Fehlen Wassertemperatur oder Netzleistung länger als fünf Minuten, geht der Heizstab aus.
- Beim Beenden von Home Assistant geht der Heizstab aus, wenn ihn die Integration eingeschaltet hat.
- Die Netzleistung muss bei Einspeisung negativ sein.
- **WP-Soll absenken:** Bleibt die Sonne länger aus, hält die Wärmepumpe das Wasser nur auf dem abgesenkten Wert. Bei dauerhaft niedrigen Temperaturen können sich Legionellen vermehren. Prüfe deshalb, ob der Legionellenschutz der Wärmepumpe aktiv ist.

## Takterkennung

| Einstellung | Vorgabe | Bedeutung |
| --- | --- | --- |
| Aktiv | Ein | Schaltet die Funktion ein oder aus |
| Takten ab Anzahl Starts | 4 | So viele Starts … |
| Takten im Zeitraum von | 120 min | … in diesem Zeitraum gelten als Takten |
| Meldung senden | Ein | Aus: Takten wird nur angezeigt |
| Erneut melden nach | 6 h | Frühestens dann kommt die nächste Meldung |
| Bei Takten in Bereitschaft | Aus | Stellt die Wärmepumpe bei Takten auf Bereitschaft und danach zurück. Aus: Es wird nur gemeldet |
| Dauer der Bereitschaft | 60 min | Danach kommt der vorherige Modus zurück, im Heizbetrieb also Heizen |

**Bereitschaft bei Takten**

- Die Einstellungen erscheinen nur, wenn ein Betriebsmodus zugeordnet ist.
- Umgeschaltet wird, sobald der Verdichter steht. Ein laufender Verdichter wird nicht abgewürgt, Warmwasser und Abtauen werden erst beendet.
- Beim Kühlen und im Sommerbetrieb wird nur gemeldet.
- Nach der Bereitschaft zählen nur neue Starts. Eine weitere folgt also erst, wenn es wirklich wieder taktet.
- Stellst du den Modus zwischendurch von Hand um, bleibt er so.
- Während der Bereitschaft heizt die Wärmepumpe nicht. Ein fälliges Nachladen von Warmwasser wartet so lange.
- Wird Home Assistant beendet, endet auch die Bereitschaft. Fällt es ohne Herunterfahren aus, bleibt sie bestehen, bis es wieder läuft.

- „Testmeldung senden“ schickt eine Meldung an die gewählten Ziele. Ohne Ziel erscheint sie in Home Assistant.
- Fällt die Verbindung zur Wärmepumpe kurz aus, zählt das nicht als Start.

## WP Sperre

Kontakt ein bedeutet gesperrt, Kontakt aus bedeutet freigegeben.

| Einstellung | Vorgabe | Bedeutung |
| --- | --- | --- |
| Zeitsteuerung | Ein | Schaltet die Funktion ein oder aus. Eine laufende Sperre wird dabei aufgehoben |
| Sperren um | 20:00 | |
| Freigeben um | 07:00 | Liegt die Zeit nicht nach „Sperren um“, gilt sie am nächsten Tag |

- Von Hand geschaltet gilt bis zum nächsten Schaltpunkt.
- Verpasste Schaltungen (Neustart, Kontakt nicht erreichbar) werden nachgeholt.
- Sind beide Zeiten gleich, wird nicht gesperrt.

## Kühlbetrieb

Wird es heute wärmer als „Kühlen über“, stellt die Integration den Betriebsmodus zu „Kühlen von“ auf `cooling` und zu „Kühlen bis“ auf „Modus danach“.

| Einstellung | Vorgabe | Bedeutung |
| --- | --- | --- |
| Aktiv | Ein | Schaltet die Funktion ein oder aus. Selbst gestartetes Kühlen wird dabei beendet |
| Kühlen über | 30 °C | Verglichen wird mit der zugeordneten „Temperatur heute“ |
| Kühlen von / bis | 07:00 / 20:00 | |
| Modus danach | standby | Zur Wahl stehen die Modi der Wärmepumpe |

- Steigt die Vorhersage erst nach „Kühlen von“ über den Wert, startet das Kühlen dann. Sinkt sie wieder, läuft es bis „Kühlen bis“ weiter.
- Wählst du während der Kühlzeit von Hand einen anderen Modus, bleibt er. Am nächsten Tag kühlt die Automatik wieder.
- Zurückgestellt wird nur, wenn die Wärmepumpe zu „Kühlen bis“ wirklich kühlt. An allen anderen Tagen bleibt der Modus unverändert.

### Taupunktwächter

Vergleicht den Vorlauf mit dem höchsten Taupunkt aller Räume. Der Abstand ist die Taupunktreserve. Dafür müssen „Vorlauf“ und mindestens ein Raum zugeordnet sein.

| Einstellung | Vorgabe | Bedeutung |
| --- | --- | --- |
| Taupunktwächter | Ein | Schaltet nur den Wächter ein oder aus |
| Stopp unter Reserve | 1 K | Liegt die Reserve 3 Minuten darunter, stellt die Integration auf „Modus danach“. Unter 0 K sofort |
| Weiter ab Reserve | 2 K | So viel Abstand braucht es zum Starten und zum Weiterkühlen |
| Meldung bei Stopp | Ein | Geht an dieselben Ziele wie die Takt-Meldung |

- Er wirkt auch, wenn du das Kühlen von Hand einschaltest oder „Aktiv“ ausgeschaltet ist.
- Nach einem Stopp vergehen mindestens 30 Minuten. Weiter gekühlt wird nur, wenn der Taupunkt gefallen ist: Verglichen wird mit dem Vorlauf beim Stopp, weil sich stehendes Wasser von selbst erwärmt.
- Fehlen Vorlauf oder alle Taupunkte 10 Minuten lang, wird ebenfalls gestoppt.
- Ein einzelner Raum ohne Daten wird übergangen und in der Raumkarte angezeigt. Dieser Raum ist dann nicht geschützt.

## Räume und Raumkarte

Räume legst du über das Zahnrad an, einzeln unter „Räume bearbeiten“ oder alle auf einmal unter „Räume als Text einfügen“:

```yaml
- name: Bad
  etage: Obergeschoss
  temperatur: sensor.bad_temperatur
  feuchte: sensor.bad_luftfeuchtigkeit
```

- Den Taupunkt berechnet die Integration. Je Raum entsteht im Gerät „Räume“ ein Sensor, zum Beispiel `sensor.raume_bad_taupunkt`.
- Sind noch keine Räume eingetragen, schlägt „Räume bearbeiten“ passende aus deinen Bereichen vor. Erkannt wird ein Bereich, wenn dort Temperatur und Luftfeuchte hinterlegt sind oder genau ein Gerät beides misst.
- Eine zusätzliche Zeile `taupunkt` mit einem eigenen Sensor ist möglich. Er wird nur genutzt, wenn Temperatur oder Feuchte fehlen.

Fürs Dashboard:

```yaml
type: custom:daikin-raumklima-card
titel: Räume          # optional
etage: Obergeschoss   # optional, zeigt nur diese Etage
status: true          # Lage und Vorlauf oben
raeume: true          # Liste der Räume
legende: true         # Erklärung zum Balken
```

![Raumkarte im Dashboard (Beispieldaten)](docs/raumklima.png)

## Arbeitszahl

Wärme geteilt durch Strom, summiert über Tag, Monat und Jahr. Nötig sind thermische Leistung, elektrische Leistung und der Verdichter. Mit der Betriebsart wird nach Heizen, Warmwasser und Kühlen getrennt.

- Gezählt wird nur bei laufendem Verdichter.
- Wärme und Strom werden nur intern aus der Leistung aufsummiert, eigene Sensoren gibt es dafür nicht.
- „Aktuell“ ist der Mittelwert der letzten Minute.
- „Gesamt“ umfasst alles außer Kühlen.
- Abtauen entzieht dem Haus Wärme und wird beim Heizen abgezogen.
- Gezählt wird ab der Installation, frühere Werte fehlen. Unter 0,1 kWh Strom zeigt der Sensor noch nichts.
- Lücken über zwei Minuten, zum Beispiel bei einem Neustart, werden ausgelassen.
- Den Wert des Zeitraums davor findest du in den Attributen.

## Abtaudiagnose

![Abtaudiagnose](docs/abtauen.png)

```yaml
type: custom:daikin-abtau-card
titel: Abtaudiagnose  # optional
diagramm: true
werte: true           # Abstand zu den Grenzen, Laufzeit seit dem letzten Abtauen
liste: true           # die letzten fünf Abtauvorgänge
bilder: true          # gespeicherte Abtaubilder
```

Nötig sind unter „Entitäten zuordnen“ die Außenluft (Ta) und der Wärmetauscher (Tb) des Außengeräts. Mit dem „Abtauvorgang“ (ein, solange abgetaut wird) kommen die Punkte der Abtauvorgänge dazu.

Die Verdampfungstemperatur (Te) ist freiwillig. Das Handbuch nennt für das Diagramm „Te oder Tb“. Te gibt es nur bei Außengeräten, deren Drucksensor beim Heizen auf der Niederdruckseite sitzt (zum Beispiel ERLQ016CAW1 und RRLQ011CAW1). Dort steht sie neben Tb im Diagramm und bei jedem Abtauvorgang, und beim Auslöser zählt die kältere der beiden. Bei RRLQ006CAV3 und RRLQ008CAV3 sitzt er auf der Hochdruckseite, dort zählt nur Tb, und das Feld bleibt leer.

| Bereich | Bedeutung |
| --- | --- |
| Kein Abtauen | Der Wärmetauscher ist warm genug |
| Abtauen nach 2 Stunden | Kalt, aber abgetaut wird erst nach 2 Stunden Laufzeit des Verdichters |
| Abtauen angefordert | Kalt genug zum Abtauen, frühestens aber nach 25 Minuten Laufzeit |

Gezählt wird die Laufzeit seit dem Ende des letzten Abtauens. Ein Abtauvorgang endet, wenn der Wärmetauscher 12 °C erreicht, das Wasser auf 2,5 °C abkühlt oder der Hochdruck zu hoch wird, spätestens nach 10 Minuten.

| Einstellung | Vorgabe | Bedeutung |
| --- | --- | --- |
| Aktiv | Ein | Schaltet die Diagnose ein oder aus |
| Punkte anzeigen für | 7 Tage | So lange bleibt ein Abtauvorgang im Diagramm, höchstens 31 Tage |

- Ein Punkt zeigt den kältesten Wärmetauscher in den drei Minuten vor der Meldung. Beim Abtauen wird er schnell warm, der Punkt läge sonst zu hoch. Antippen zeigt Uhrzeit, Werte, Laufzeit, Dauer und Auslöser.
- Beim ersten Start werden frühere Abtauvorgänge aus der Aufzeichnung von Home Assistant geholt, so weit sie reicht.
- Ein hohler Punkt ist ein Vorgang, den die Werte oben nicht erklären: Er kam zu früh, oder Wärmetauscher und Verdampfung waren zu warm, ohne dass der Verdichter lange gelaufen ist. Kommt das oft vor, rechnet dein Gerät anders als hier angenommen.
- Ist die Wärmeleistung zugeordnet, merkt sich die Diagnose den mittleren Wert der letzten zehn Minuten vor dem Abtauen, ebenso bei Te. So siehst du, ob bei hoher Leistung früher abgetaut wird.
- Ein lila Punkt ist ein Vorgang, bei dem der Wärmetauscher warm genug war, der Verdichter seit dem letzten Abtauen aber mindestens 8 Stunden gelaufen ist. Vermutlich holt das Gerät damit Öl zum Verdichter zurück: Laut Handbuch übernimmt das im Heizbetrieb das Abtauen, einen Zeitpunkt nennt es nicht. Ab zwei solchen Vorgängen zeigt „Seit dem letzten Abtauen“, wann der nächste ansteht. Grundlage ist die mittlere Laufzeit der bisherigen.
- Die Werte stammen aus dem Daikin-Servicehandbuch ESIE12-04A für die Außengeräte ERLQ004–008CAV3, ERLQ011–016CA und ERHQ011–016BA in Werkseinstellung. Andere Geräte können abweichen.
- Die Linien reichen bis −25 °C, das Diagramm beginnt bei −20 °C. Kältere Werte sind am Rand eingezeichnet.
- Die Diagnose zeigt nur an, sie greift nicht in die Wärmepumpe ein.

## Abtaubild

![Bilder in der Karte, große Ansicht und Einstellungen (Beispieldaten)](docs/abtaubild.png)

Zu Beginn jedes Abtauens nimmt eine Kamera ein Bild auf und schickt es mit einer Meldung aufs Handy. Nötig sind unter „Entitäten zuordnen“ der „Abtauvorgang“ und die „Kamera“. Alles andere ist freiwillig:

- **Kameraposition:** eine Auswahl-Entität (`select`), mit der die Kamera eine gespeicherte Position anfährt. Der Ablauf ist dann: hinfahren, warten, Bild, zurückfahren, Meldung.
- **Abtaubild an:** eigene Ziele für diese Meldung. Bleibt das Feld leer, gelten die Ziele unter „Benachrichtigung an“.

| Einstellung | Vorgabe | Bedeutung |
| --- | --- | --- |
| Aktiv | Ein | Schaltet die Funktion ein oder aus |
| Kameraposition für das Bild | Nicht bewegen | Position, die vor dem Bild angefahren wird |
| Wartezeit vor dem Bild | 3 s | Zeit zum Schwenken und Scharfstellen, 0 bis 60 Sekunden |
| Kameraposition danach | Nicht bewegen | Position nach dem Bild |
| Meldung mit Bild | Ein | Aus: Das Bild wird nur gespeichert |
| Titel, Text | „WP Abtauen“, „Es wird abgetaut! Auslöser: {ausloeser}“ | Platzhalter siehe unten |
| Bilder behalten | 15 | Ringspeicher mit 1 bis 100 Bildern, das älteste fällt heraus |

Platzhalter für Titel und Text: `{ausloeser}`, `{aussen}`, `{waermetauscher}`, `{laufzeit}` und `{uhrzeit}`. Auslöser und Laufzeit kommen aus der Abtaudiagnose.

- „Testbild“ spielt den ganzen Ablauf durch, auch wenn gerade nicht abgetaut wird.
- „Letztes Bild“ ist eine Bild-Entität, zum Beispiel für eine Bildkarte oder eigene Automationen.
- Die Abtaukarte zeigt alle gespeicherten Bilder. Antippen öffnet sie groß, das Kamerasymbol in der Liste öffnet das Bild zum Vorgang. Mit `bilder: false` bleiben sie weg.
- Die Bilder liegen in `/config/daikin_waermepumpe_addon/abtaubilder` und sind nur nach Anmeldung abrufbar. Sie sind im Backup enthalten und werden gelöscht, wenn du die Integration löschst.
- Kommt zweimal kein Bild, wird trotzdem gemeldet, mit einem Hinweis.
- Benachrichtigungs-Entitäten können keine Bilder empfangen. Wähle für das Handy den Dienst `notify.mobile_app_…`.

## Einstellungen im Dashboard

Diese Karte zeigt Status und Einstellungen einer Funktion. Die Entitäten findet sie selbst, eigene Namen musst du nicht eintragen.

```yaml
type: custom:daikin-funktion-card
funktion: takten      # alle, warmwasser, heizstab, takten, sperre, kuehlen, abtauen, abtaubild, arbeitszahl
titel: Takterkennung  # optional
status: true          # Messwerte und Status
einstellungen: true   # Einstellungen
```

Mit `alle` erscheint nur der Schalter zum Ein- und Ausschalten jeder Funktion.

## Schreibvorgänge

Schwankende Werte werden nur in festem Takt angezeigt, damit die Datenbank von Home Assistant klein bleibt:

- **Jede Minute:** Taupunkte, Taupunktreserve, „Warmwasser Ist“, „Außentemperatur Ist“ und die aktuelle Arbeitszahl
- **Alle 5 Minuten:** Arbeitszahlen für Tag, Monat und Jahr

Zähler und Einstellungen liegen zusätzlich in einer kleinen Datei. Sie wird bei Änderungen, bei jedem Start und Stopp des Verdichters und im Betrieb alle 30 Minuten gespeichert. Nach einem Stromausfall fehlt also höchstens eine halbe Stunde. Geregelt wird unabhängig davon sofort, auch der Taupunktwächter.

## Entfernen

Beim Deaktivieren oder Löschen werden eine laufende Sperre, die Bereitschaft wegen Taktens und selbst gestartetes Kühlen beendet, das Soll zurückgestellt und ein selbst eingeschalteter Heizstab ausgeschaltet.

## Tests

```
pip install pytest-homeassistant-custom-component
pytest
```
