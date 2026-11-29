# Release candidate 1.0.0-rc1
This is not a stable release until Windows acceptance passes. The installer is a single Inno Setup EXE, per-user, Windows 11 x64. AI weights, optional Pyannote environment and Ollama remain separate. No signing certificate is available. Do not use for sensitive production recordings until security and licensing review.
Acceptance: unit tests; installed self-test; GUI startup; real Polish ASR with a reference; playback and editing; nine exports; resume; diarization; reinstall preserving user data; uninstall preserving projects. CI smoke test covers only a subset. 
To build: GitHub Actions > Windows Setup > Run workflow > main > publish. Successful build publishes a prerelease with EXE and SHA256 text file. Local alternative: Build-Setup.cmd with real static FFmpeg binaries and Inno Setup installed.
User data: %USERPROFILE%\TranscriptionStudio. Back up before upgrade. No automatic deletion of this directory.
