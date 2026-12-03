# Add a QabatiyaHUD widget

The Arabic five-day forecast is available in Rainmeter **Manage → Skins → QabatiyaHUD → CustomWidgets → Forecast5Day**. Select its INI and choose **Load**. The dual-monitor layout leaves the forecast unloaded by default. Drag the forecast to either display and Rainmeter will remember its position.

1. Copy `_Template/Template.ini` to a new folder under `CustomWidgets` and rename it.
2. Keep the shared includes. `#@#` points to `@Resources\`; `Variables.inc` defines colors and fonts, `State\live_data.inc` supplies the starting snapshot, and `Styles.inc` provides the shared text style.
3. Use `#Weather#`, `#Ramadan#`, or `#ForecastDay1#` through `#ForecastDay5#` in meters with `DynamicVariables=1`. Forecast descriptions and temperatures use the corresponding `ForecastDesc`, `ForecastMax`, and `ForecastMin` suffixes. The template's script measure keeps the variables current.
4. Save every Rainmeter INI and INC as UTF-16 LE with BOM. Refresh Rainmeter, then load the new skin from **Manage**.

The controller refreshes the snapshot every 30 seconds and attempts weather updates every 15 minutes. Aladhan method 23 supplies the Qabatiya prayer table. When a date has no cached prayer times, the controller calculates solar times locally. The Hijri badge counts calendar days according to Umm al-Qura. Local crescent announcements can give a different start date.

## Companion widgets

- The dual layout enables VerseHadith, YearDots, Matches, and Markets on the primary display. Manage the four skins independently in Rainmeter.
- Set `VerseMode=3min` in `@Resources/Variables.inc` to rotate every three minutes. The default is `Daily`. Quran text comes from Al Quran Cloud after verification of its verse number. A curated verse and an excerpt from Sahih al-Bukhari remain available offline.
- Set `MatchTeams` to exact TheSportsDB club names or IDs separated by `|`. An empty setting displays all available fixtures. The public API key is the default. The panel shows up to four matches and keeps their kickoff times in Asia/Hebron.
- Markets shows cached Yahoo Finance quotes for gold and silver futures, the USD/ILS rate, and three US indices. Quotes can be delayed and reflect the last available session. The header shows the latest quote timestamp.
- Add `@IncludeFrost=#@#Widgets\Frost.inc` after the other includes to use the shared rounded blur on a new skin. Set `GlassZone=Left`, `Center`, or `Right` in the snapshot measure. The controller samples Windows' transcoded wallpaper file and publishes the three zone palettes into the live snapshot.
