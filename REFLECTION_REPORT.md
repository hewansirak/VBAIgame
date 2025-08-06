# Reflection Report

I initially attempted to implement OpenAI's Realtime API using WebSocket connections for true low-latency speech-to-speech communication. However, I encountered multiple technical challenges that made this approach unfeasible for the time givess.

I discovered that the OpenAI Realtime API was still in beta and had significant stability issues. After multiple failed attempts, I realized the beta API was too unstable for production use and decided to pivot to a more reliable approach that I saw on youtube. 

I switched to  **Whisper API** for Speech-to-Text conversion, **GPT-4** for natural language processing and **TTS-1 API** for Text-to-Speech synthesis which worked perfectly.

The other problem I faced was the voice assistant was processing audio twice - once through its own processing loop and once through the game's dialogue system. This caused duplicate responses where NPCs would give multiple answers to a single question. which I modified the voice assistant to only handle speech-to-text conversion and send the transcribed text to the game via callbacks. The game then handles AI response generation and calls the voice assistant's `speak()` method when needed. This eliminated the duplicate response problem.

I faced challenges with audio buffer management **Empty audio buffers** causing API errors, and **Thread synchronization** issues between audio capture and processing which I implemented a thread-safe queue system for audio processing, proper audio format handling (float32 ↔ PCM16), and synchronized audio streams for real-time playback.

Finally, I created a modular architecture with:

- **Separate threads** for audio capture, processing, and playback
- **Callback system** for communication between voice assistant and game
- **Dynamic voice assignment** for NPCs (HR: alloy, CEO: onyx, CTO: echo, CFO: sage)
- **Interruption handling** with keyboard controls and voice activity detection

Despite the initial setbacks with the Realtime API, I successfully implemented a robust speech-to-speech system that:

- Provides real-time voice interaction with NPCs
- Maintains character-appropriate voices
- Supports both text and voice input/output
- Handles interruptions gracefully
- Achieves acceptable latency for real-time conversation

