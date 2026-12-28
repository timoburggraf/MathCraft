# AP 2 (1.28): Bau – zwei Apps aus einem Kern, Schrifterkennung

Scope: Nur ändern/anlegen: `build/build.py`, `build/android.sh`, `android/app/build.gradle`,
`android/app/src/main/java/de/burggraf/mathcraft/MainActivity.java`, `android/app/src/handy/**`, `android/app/src/tablet/**`, `.gitignore`.
NICHT anfassen: `src/`, `tutor/`, `docs/`, Tests, `dist/` (was dort liegt, wird ausgeliefert). Projekt: dieses Repo.

Pflichtlektüre: die genannten Dateien, dazu als Vorbild (nur lesen) in `<Vokabel-Quest>`:
`git diff a356180 HEAD -- android/app/build.gradle build/build.py build/android.sh .gitignore`, `android/app/src/{handy,tablet}/**`.

Leitplanken: Kein commit, kein push, keine Installation auf Geräten (`adb install` verboten; die angeschlossenen Geräte gehören Kindern),
kein Schreiben nach `dist/`. `versionCode`/`versionName` nicht erhöhen: Release-Bau nur mit einer Kopie des Schritts bzw. danach
`git checkout`-freie Rücksetzung auf 27/1.27. Schlüssel und Passwörter nie ausgeben. Keine Heimnetz-Adresse in neuen Zeilen.

Lage: MathCraft hat `versionCode 27`, keine Flavors, Bau mit `MC_`-Variablen (`MC_KEYSTORE`, `MC_VERSION_NAME`, `MC_SERVER`). `src/tablet.js`
und `src/tablet.css` entstehen gerade parallel; in `src/app.html` kommen die Marker `/*__TABLET_CSS__*/` und `/*__TABLET_JS__*/` dazu.
Bis dahin zum Probieren eine Kopie im Scratchpad verwenden, nicht `src/` ändern.

Aufgaben:
1. `build.gradle`: Flavors `handy`/`tablet` (Dimension `geraet`), Tablet mit `minSdkVersion 23`, `abiFilters "arm64-v8a"` und
   `tabletImplementation 'com.google.mlkit:digital-ink-recognition:19.0.0'`; `-Pprobe` wie im Vorbild (applicationIdSuffix `.probe`, x86_64, Abbruch, wenn
   die Seite nicht mit `MC_PROBE=1` gebaut ist). Gleiche applicationId und Signatur für beide.
2. `Geraet.java` je Flavor und `MainActivity` wie im Vorbild; `MathCraftCredentialsPlugin` bleibt für beide angemeldet.
3. `StiftPlugin.java` im Tablet-Flavor nach dem Vorbild, Plugin-Name `Stift`, Methoden `bereit()` und `lesen({striche, breite, hoehe})`. Zwei Modelle: `de`
   und `en-US`. Rückgabe `{deutsch:[Kandidaten], englisch:[Kandidaten]}`. Optionaler Aufrufwert `vortext` (String, Standard "") geht in `setPreContext`.
   Tablet-Manifest: Querformat wie im Vorbild, sonst nichts Neues; `allowBackup=false` und die Netzsperre bleiben erhalten.
4. `build.py`: erzeugt `index.html` (handy) und `index-tablet.html` (tablet) wie im Vorbild; `BUILD` bekommt `geraet` und bei
   `MC_PROBE=1` `probe:true` mit `server:""`. mot1–mot5 nur in der Tablet-Fassung; Handybilder in der Breite wie vor den Tablet-Bildern
   (WIDE 1000 px, sonst 700), Tablet wie heute 1400 bzw. 1200 px. Fehlende Marker sind ein harter Fehler.
5. `android.sh`: beide Seiten bauen, Tablet-Seite nach `android/app/src/tablet/assets/public/index.html`, beide APKs nach
   `${MC_ZIEL:-dist}` als `MathCraft.apk` und `MathCraft-Tablet.apk`, dazu `version.json` und `version-tablet.json` (`MC_NOTES`, `MC_NOTES_TABLET`);
   `install` wählt anhand der Gerätemerkmale die richtige APK.
6. `.gitignore`: `index-tablet.html` und `android/app/src/tablet/assets/`.

Abnahme: (a) `cd android && ./gradlew assembleHandyDebug assembleTabletDebug --console=plain -q` ohne Fehler (dieselbe Java-/SDK-Umgebung
wie `android.sh`), (b) `aapt dump badging` beider APKs zeigt `de.burggraf.mathcraft`, (c) `unzip -l` der Tablet-APK zeigt `libdigitalink`
für arm64, die Handy-APK nicht, (d) das zusammengeführte Tablet-Manifest enthält die Querformat-Vorgabe und keine Klartext-Freigabe,
(e) `bash -n build/android.sh`.

Rückgabe: geänderte Dateien, kurze Diff-Zusammenfassung, Ausgaben von (a) bis (e) im Original, APK-Größen, offene Punkte.

Stopp-Regeln: Stoppe sofort und melde zurück, wenn (a) die vorgefundene Lage von „Lage“ abweicht, (b) eine Entscheidung nötig ist, die hier
nicht vorgegeben ist, oder (c) derselbe Schritt zweimal gescheitert ist – dann mit der Fehlermeldung im Original. Triff keine eigene
Architektur-, Stellkanal- oder Scope-Entscheidung.
