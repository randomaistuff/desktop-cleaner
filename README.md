# Desktop Cleaner

A desktop icon organizer that **hides** (not deletes) your desktop clutter. Select which icons to keep—everything else gets moved to a safe backup folder.

## Features

- **Select to keep** – Check the icons you want to stay on your desktop; unchecked ones are moved to backup
- **Nothing deleted** – All moved items go to `Desktop\_DesktopCleaner_Backup`
- **Restore anytime** – One-click restore brings everything back
- **Safety** – Confirmation before cleaning, backup location shown, colliding names get suffixes

## Setup

```bash
pip install -r requirements.txt
```

## Run

```bash
python desktop_cleaner.py
```

## How it works

1. Launch the app – it scans your Desktop
2. **Uncheck** items you want hidden (checked = stays on Desktop)
3. Click **Clean Desktop** – unchecked items move to the backup folder
4. Use **Restore All** to put everything back when you want
