# Learning Time Tracker

Log the time you spend reading and learning new technology. Runs only on your
Mac; needs Python 3 and nothing else.

## Run

```bash
python3 app.py
```

Open <http://jaytimetracker.localhost:8765> (<http://127.0.0.1:8765> also works). Press Ctrl+C in the terminal to stop.

## Use

- Type a topic, type (Reading, Learning, Practice), date and time, then **Save**.
- Or press **Start timer**, and **Stop timer** when done; the time is filled in
  for you. Stopping does not save until you press **Save**.
- See totals, the last 14 days, time per topic, and **Export to CSV**.

## Settings

| Variable     | Default                        | Meaning                |
|--------------|--------------------------------|------------------------|
| `PORT`       | `8765`                         | Port to listen on      |
| `TRACKER_DB` | `~/.learning-time/entries.db`  | Where entries are kept |

The data lives in your home folder, not in this project, so it survives moving or
deleting the code. To back it up, copy that one file.

## Test

```bash
python3 -m unittest
```
