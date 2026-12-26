# RoundSense — CS2 Demo Analyzer

Turkish-first CS2 demo analysis prototype.

## First milestone
- Upload `.dem`, `.dem.zst`, `.dem.gz`
- Parse match header, rounds, players, kills, damage and utility with Awpy
- Sample player positions for a basic 2D positional replay
- Round navigation, playback speed and kill timeline
- Responsive desktop/mobile interface

## Local run
`pip install -r requirements.txt && uvicorn app:app --reload`

Open http://127.0.0.1:8000

## Limitations
- Radar currently plots player positions in a relative coordinate field; actual map artwork and per-map coordinate transforms remain to be implemented.
- FACEIT voice extraction and player-separated WAV timelines are not yet integrated. The UI must not claim audio is available until verified.
- Large demos require adequate RAM/disk. A 300 MB compressed demo may expand substantially; free hosting may not be adequate.
- Job state is currently in process memory and temporary files; server restart clears analysis state.
