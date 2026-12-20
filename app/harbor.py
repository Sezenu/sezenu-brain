"""A fictional city guide, designed for local search and an Obsidian graph."""

from argparse import Namespace
from pathlib import Path

from brain import open_vault, save


# Title, note, related titles. Each project has an automatically linked hub.
COLLECTIONS = {
    "Field Guide": [
        ("Map first", "We chose a map for the opening spread because readers arrive at three different ferry stops.", ["Ferry stops", "First print"]),
        ("Ferry stops", "Mark North Quay, Lantern Pier and the Old Market. North Quay has a step-free entrance.", ["Accessible route", "Last ferry"]),
        ("Accessible route", "The eastern ramp reaches the archive entrance without stairs.", ["Quiet rooms", "Tide chart"]),
        ("Quiet rooms", "Record the reading room before visitors arrive. The clock chimes every hour.", ["Room tone"]),
        ("Tide chart", "A high tide closes the lower path. Use the upper promenade on those days.", ["Rain plan", "Last ferry"]),
        ("Last ferry", "The night ferry leaves Lantern Pier at 22:15 on Saturdays. Confirm before printing.", ["Saturday edition"]),
        ("Pocket index", "Group places by walking time from the water.", ["Map first", "Paper size"]),
    ],
    "Print Studio": [
        ("Paper stock", "Choose recycled uncoated paper so pencil marks stay legible in bright sunlight.", ["First print", "Blue ink"]),
        ("Blue ink", "We chose blue ink for the harbor map because the old gray route disappeared in low light.", ["Map first", "Contrast check"]),
        ("Contrast check", "The night route needs a dashed outline as well as a color. Review the grayscale proof.", ["Night route", "First print"]),
        ("First print", "Run a short proof before ordering the full batch. Check the fold against the pier names.", ["Paper size", "Print deadline"]),
        ("Paper size", "The folded guide fits a coat pocket. Leave space on the inner panel for walking times.", ["Pocket index"]),
        ("Print deadline", "Deliver approved pages on Thursday morning for the Saturday launch.", ["Saturday edition", "Launch checklist"]),
    ],
    "Sound Walk": [
        ("Night route", "Begin at the clock tower, pass the market and end at Lantern Pier.", ["Clock tower", "Market voices", "Last ferry"]),
        ("Room tone", "Keep a few quiet seconds in every recording so cuts feel natural.", ["Clock tower", "Listening pass"]),
        ("Clock tower", "Use the bell as the transition between the archive and the outdoor walk.", ["Quiet rooms", "Opening sound"]),
        ("Market voices", "Use only contributions cleared for the public walk. Collect permission before recording.", ["Listening pass", "Credits"]),
        ("Opening sound", "Start with the sound of the boat approaching, followed by a single bell.", ["Listening pass", "Ferry stops"]),
        ("Listening pass", "Try the walk with the screen off. Mark any point where the directions become confusing.", ["Accessible route"]),
    ],
    "Weekend Letter": [
        ("Free After Five", "We chose the headline Free After Five because it tells readers when free entry begins.", ["Saturday edition", "Museum hours"]),
        ("Museum hours", "Friday admission becomes free at 5 PM. The west gallery remains closed.", ["Quiet rooms", "Accessible route"]),
        ("Saturday edition", "Lead with the headline, then show the ferry reminder and walking map.", ["Free After Five", "Map first", "Photo picks"]),
        ("Photo picks", "Keep the pier at dusk and the blue guide on a cafe table. Drop the blurry boat shot.", ["Blue ink", "Credits"]),
        ("Credits", "Spell out contributor names only after permission. Match images to the rights ledger.", ["Launch checklist"]),
        ("Rain plan", "If it rains, move the listening session into the archive and show the upper route.", ["Museum hours", "Night route"]),
        ("Launch checklist", "Verify prices, travel times, accessibility and source credits before publication.", ["Last ferry", "Print deadline", "Rain plan"]),
    ],
}


def build(destination):
    path = Path(destination).expanduser().absolute()
    if path.exists() and (not path.is_dir() or any(path.iterdir())):
        raise ValueError("Choose a fresh demo folder. Existing files were left alone.")
    root = open_vault(path, True)
    populate(root)
    print(f"Open this demonstration folder as an Obsidian vault: {root}")
    print('Try: python brain.py --vault "' + str(root) + '" search "Why did we choose blue ink?"')


def populate(root):
    for project, notes in COLLECTIONS.items():
        for title, body, related in notes:
            kind = "decision" if "chose" in body else "note"
            save(root, Namespace(command="add", project=project, title=title,
                                 kind=kind, body=body, link=related))
    save(root, Namespace(command="add", project=None, kind="preference",
                         title="House style", body="Use plain English and local times. Spell out place names on first mention.",
                         link=["Free After Five", "Pocket index"]))
    save(root, Namespace(command="handoff", project="Weekend Letter",
                         done="Selected the headline [[Free After Five]].",
                         decision="Keep free entry and the ferry reminder together.",
                         next="Confirm the [[Last ferry]] departure time before sending the letter."))
