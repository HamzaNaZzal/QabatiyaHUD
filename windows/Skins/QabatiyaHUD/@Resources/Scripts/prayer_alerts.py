"""Queue a due Adhan once and play selected local WAV audio from the sampler."""
from pathlib import Path
import sys

if sys.platform == "win32":
    import winsound
else:
    winsound = None


def queue_alert(now, snapshots, names, location_id, load, save, journal):
    due = [(row[key+"Epoch"], key) for row in snapshots for key in names
           if 0 <= now-row[key+"Epoch"] <= 90]
    if not due:
        return
    epoch, key = max(due)
    event_id = f"{location_id}:{key}:{epoch}"
    if load(journal).get("id") != event_id:
        save(journal, {"id": event_id, "epoch": epoch, "en": key, "ar": names[key]})


def play_alert(resources, prefs, load, save, now):
    if winsound is None:
        return
    record = load(Path(resources) / "State/prayer-alert.json")
    played = Path(resources) / "State/prayer-audio.json"
    wav = prefs["AdhanWav"]
    epoch = record.get("epoch")
    if (not wav or type(epoch) is not int or not 0 <= now-epoch <= 90
            or record.get("id") == load(played).get("id") or not Path(wav).is_file()):
        return
    save(played, {"id": record["id"]})
    try:
        winsound.PlaySound(wav, winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT)
    except RuntimeError as error:
        print(f"Adhan audio unavailable: {error}", flush=True)
