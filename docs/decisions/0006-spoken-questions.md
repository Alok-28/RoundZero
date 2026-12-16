# Day 6: spoken questions

Kokoro ONNX runs on the API host's CPU. Its model and voice files live in ignored `backend/.models/kokoro`; Compose mounts that cache so local and container runs share files. Model download is an explicit setup step, which keeps startup predictable. The API accepts a question ID rather than arbitrary text, checks session ownership in SQL, and returns an in-memory WAV with `no-store`. A bounded worker and timeout limit concurrent generation.

The browser provides Play/Stop, explicitly labels browser speech fallback, and stops playback when the question changes. The timer shows the configured target duration; the server continues to control interview state. The room reports online/offline status and offers a reload action for interrupted processing. The browser voice fallback may depend on the browser's installed voices and is not guaranteed offline.

The generated audio and microphone recording are not saved by the app. We do not log question or answer content. The current design has no streaming audio, voice selection, or automated accessibility audit.
