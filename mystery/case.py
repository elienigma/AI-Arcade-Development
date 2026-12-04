TITLE = "The Bell at Blackthorn Hall"
INTRO = "A storm has trapped you at Blackthorn Hall. Archivist Elias Vale was found dead just as the library clock struck nine."
ROOMS = {
    "foyer": {"name": "Foyer", "detail": "Rain lashes the stained-glass door.", "clue": "A guest register shows five people inside after the bridge flooded."},
    "library": {"name": "Library", "detail": "You face a desk, a stopped clock, and an empty display plinth.", "clue": "The plinth has a wax outline matching the missing brass seal."},
    "conservatory": {"name": "Conservatory", "detail": "Condensation runs down the greenhouse panes.", "clue": "A clean raincoat hangs beside dry boots. The garden alibi is doubtful."},
    "service_hall": {"name": "Service hall", "detail": "A cramped corridor runs behind the library wall.", "clue": "A circuit log records Mara's service key opening the library door at 08:58."},
}
SUSPECTS = {
    "mara": {"name": "Mara Quill", "persona": "Restorer, clipped and defensive. Claims to have worked in the garden."},
    "rowan": {"name": "Rowan Bell", "persona": "Clockmaker, precise. Took the library clock off its chime circuit at eight."},
    "iris": {"name": "Iris Vale", "persona": "Heir, anxious. Heard Elias arguing over a forged provenance letter."},
    "owen": {"name": "Owen Pike", "persona": "Caretaker, observant. Remembers checking the bridge with Iris."},
    "ada": {"name": "Ada Shaw", "persona": "Reporter, skeptical. Has a photograph of the display taken before dinner."},
}
FILES = {
    "provenance": "The disputed provenance letter claims a seal was donated in 1891. Elias circled an incorrect date before dinner.",
    "clock": "Maintenance notes show the library chime was disabled at eight. Any later chime came from the foyer.",
    "key": "Only the assigned restorer had a service key for the short corridor at the time of the incident.",
}
TOOLS = ["brass seal", "letter opener", "fire poker", "glass decanter"]
