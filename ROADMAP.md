# WebMisja Transcription Studio
Windows 11 x64 | PL/EN | offline-first | WebMisja.pl

## Roadmap
0. Architecture, privacy, reference audio diagnostics, acceptance criteria.
1. Local audio probe and immutable source SHA-256.
2. FFmpeg lossless working copies, waveform, quality diagnostics.
3. Conservative noise reduction, high-pass, dynamic compression and limiting; A/B original vs enhanced.
4. Advanced denoising and dereverberation (optional models, license audit).
5. Local Faster Whisper multilingual engine, CPU INT8 and NVIDIA CUDA, explicit model provisioning.
6. Difficult audio multi-pass recognition (original and enhanced), disagreement flags, targeted retries; no invented words.
7. Word timestamps, VAD with padding and comparison without VAD, long recording checkpointing.
8. Speaker diarization, overlapping speech flags, manual speaker labels.
9. PySide6 desktop interface, keyboard navigation, accessible labels, PL/EN, dark/light.
10. Synchronized player, waveform, editing and uncertain segments.
11. Projects, SQLite, autosave, versions, crash recovery, queue and cancellation.
12. TXT, JSON, SRT, VTT, DOCX and PDF exports.
13. Optional local AI analysis and explicit opt-in cloud integration.
14. Redaction, provenance, Windows credential storage, retention and encrypted storage design.
15. Hardware benchmarks and quality evaluation (WER/CER on manually verified samples).
16. Windows CI, dependency lock, SBOM, license review, installer EXE, signed release and rollback.

## Quality gates
Never overwrite source. No private recordings, transcripts or credentials in Git.
Compare raw and enhanced audio; enhancement must not silently replace original.
Do not infer missing speech; flag uncertainty and retain timestamps.
Measure WER/CER, false speech in silence, speaker attribution and resource consumption. No accuracy claim before tests.
Reference sample measurements: ~728 s, AAC mono 48 kHz, mean -26.2 dBFS, peak 0 dBFS, integrated -26.1 LUFS. Peak alone does not establish clipping.
## Status
Planning only; Windows runtime and ASR not yet validated. No recording distributed.
