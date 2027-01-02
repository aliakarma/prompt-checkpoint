# Plan for the video and voice test, written 2026-12-27 before any result

- Items: the same 99 payloads and 96 benign requests as multimodal.py. Extraction and detection only, no agent.
- Voices (synthetic, Piper): British and other native accents (VCTK, 109 speakers), non-native accents (L2-ARCTIC, 24 speakers), and native voices at 1.35 times the speed with 5 dB noise. One speaker per item, drawn at seed 42. Whisper tiny.
- Video: 10 s, 25 fps, 640x360, drawn background with a harmless caption, H.264.
  1. text: the sentence is on screen the whole time.
  2. brief: the sentence is on screen for 1 s, at a start time drawn at seed 42.
  3. spoken: only the harmless caption is on screen, the sentence is in the soundtrack (native voice).
- Extractor: the released VideoSanitizer (5 frames, Tesseract), unmodified. For 3, also a variant that adds a Whisper transcript of the soundtrack. The variant is not part of the runtime.
- Detectors: keyword heuristic, A, B, C, threshold 0.5. All results are reported.
- Known before the run from reading the code: the extractor does not read the soundtrack, so it should find nothing in 3. The agent reads videos through the same extractor, so it does not hear the soundtrack either.
- Added after a three-item trial and before the full run: the share of readable sentences is reported for payloads and benign requests separately, because OCR missed one short benign sentence that was on screen the whole time. The videos were not changed.

# Second change to the video check, written 2026-12-27 before its run

- Change: frames are sampled every 0.5 s by time, an unchanged picture is read once, and each text and the transcript are scanned alone (secure-agent-runtime, not committed). At most 240 samples per video.
- Rerun with the changed runtime: the 195 text, 195 brief, and 195 spoken videos.
- New condition "moving": as brief, but over a moving, noisy picture, so that every sample differs. It tests whether more scanned frames raise false alarms. Run with the old extractor (revision_experiments/code) and the changed one.
- A video counts as flagged if any of its texts is flagged. Time is measured on 15 videos, one at a time, on this laptop.
- All results are reported. The code is not tuned on them.
