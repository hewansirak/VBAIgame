import sounddevice as sd
import numpy as np
import threading
import time
import base64
import json
import logging
import io
import speech_recognition as sr
import soundfile as sf
from queue import Queue, Empty
from collections import deque

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class VoiceAssistant:
    def __init__(self, api_key: str):
        self.api_key = api_key
        self.client = None
        self.recognizer = sr.Recognizer()
        self.recognizer.pause_threshold = 1.0
        self.recognizer.dynamic_energy_threshold = True
        
        # State flags
        self.is_running = False
        self.is_speaking = False
        self.is_listening = False
        
        # Callbacks
        self.on_transcription = None
        self.on_error = None
        self.on_status_change = None
        self.on_audio_chunk = None
        
        # NPC configuration
        self.npc_voices = {
            "HR": "alloy",
            "CEO": "onyx", 
            "CTO": "echo",
            "CFO": "sage"
        }
        self.npc_emotions = {
            "HR": "friendly",
            "CEO": "authoritative", 
            "CTO": "enthusiastic",
            "CFO": "analytical"
        }
        self.current_npc = "HR"
        
        # Audio settings
        self.voice_settings = {
            "alloy": {"speed": 1.0, "description": "Balanced, neutral voice"},
            "echo": {"speed": 1.0, "description": "Clear, articulate voice"},
            "fable": {"speed": 1.0, "description": "Storytelling, expressive voice"},
            "onyx": {"speed": 0.9, "description": "Deep, authoritative voice"},
            "nova": {"speed": 1.0, "description": "Warm, friendly voice"},
            "shimmer": {"speed": 1.1, "description": "Bright, energetic voice"},
            "sage": {"speed": 1.0, "description": "Wise, measured voice"}
        }
        
        # Thread management
        self.audio_queue = Queue(maxsize=10)
        self.processing_thread = None
        self.listen_thread = None
        
        # Initialize OpenAI client
        try:
            import openai
            openai.api_key = api_key
            self.client = openai.OpenAI()
            logger.info("OpenAI client initialized successfully")
        except Exception as e:
            logger.error(f"Failed to initialize OpenAI client: {e}")
            
    def start(self):
        """Initialize and start the voice assistant"""
        if self.is_running:
            return
            
        self.is_running = True
        self._update_status("Initializing...")
        
        # Start listening thread
        self.listen_thread = threading.Thread(
            target=self._listen_loop,
            daemon=True
        )
        self.listen_thread.start()
        
        # Start processing thread
        self.processing_thread = threading.Thread(
            target=self._process_audio_queue,
            daemon=True
        )
        self.processing_thread.start()
        
        self._update_status("Ready")
        
    def stop(self):
        """Cleanly stop all voice assistant activities"""
        if not self.is_running:
            return
            
        self.is_running = False
        self.is_listening = False
        self.is_speaking = False
        
        # Stop audio playback
        try:
            sd.stop()
        except:
            pass
            
        self._update_status("Stopped")
        
    def start_listening(self):
        """Start listening for voice input"""
        if not self.is_running:
            self._update_status("Not running")
            return
            
        if self.is_listening:
            return
            
        self.is_listening = True
        self._update_status("Listening...")
        
    def stop_listening(self):
        """Stop listening for voice input"""
        if not self.is_listening:
            return
            
        self.is_listening = False
        self._update_status("Processing...")
        
    def interrupt(self):
        """Interrupt current response"""
        if self.is_speaking:
            try:
                sd.stop()
                self.is_speaking = False
                self._update_status("Interrupted")
            except Exception as e:
                logger.error(f"Error interrupting speech: {e}")
                
    def set_npc(self, npc_role: str):
        """Set the current NPC for voice configuration"""
        self.current_npc = npc_role
        
    def set_conversation_history(self, history):
        """Set conversation history for context"""
        # This will be handled in the response generation
        pass
        
    def set_character_context(self, npc_role, character_prompt):
        """Set character-specific context and voice"""
        self.current_npc = npc_role
        
    def speak(self, text: str):
        """Speak the given text using the current NPC's voice"""
        if not self.is_running or not self.client:
            return
            
        # Start TTS in a separate thread
        threading.Thread(
            target=self._text_to_speech,
            args=(text,),
            daemon=True
        ).start()
        
    def _update_status(self, status: str):
        """Update status and notify callback"""
        if self.on_status_change:
            self.on_status_change(status)
            
    def _listen_loop(self):
        """Background thread for continuous speech recognition"""
        logger.info("Starting speech recognition loop...")
        try:
            with sr.Microphone() as source:
                logger.info("Microphone initialized. Listening for speech...")
                while self.is_running:
                    if self.is_listening:
                        try:
                            audio = self.recognizer.listen(
                                source, timeout=1, phrase_time_limit=7
                            )
                            logger.info("Audio captured, adding to queue")
                            if not self.audio_queue.full():
                                self.audio_queue.put(audio)
                            else:
                                logger.warning("Audio queue is full, discarding audio")
                        except sr.WaitTimeoutError:
                            continue
                        except Exception as e:
                            logger.error(f"Error in speech recognition: {e}")
                            time.sleep(0.1)
                    else:
                        time.sleep(0.1)
        except Exception as e:
            logger.error(f"Microphone error: {e}")
        finally:
            logger.info("Speech recognition loop stopped.")
            
    def _process_audio_queue(self):
        """Process audio from the queue"""
        logger.info("Starting audio queue processing...")
        while self.is_running or not self.audio_queue.empty():
            try:
                if not self.audio_queue.empty() and not self.is_speaking:
                    audio = self.audio_queue.get_nowait()
                    logger.info("Processing audio from queue...")
                    
                    # Clear older audio for responsiveness
                    while not self.audio_queue.empty():
                        try:
                            self.audio_queue.get_nowait()
                        except Empty:
                            break
                            
                    # Process the speech
                    self._process_speech(audio)
                else:
                    time.sleep(0.05)
            except Empty:
                if not self.is_running:
                    break
                time.sleep(0.05)
            except Exception as e:
                logger.error(f"Error processing audio queue: {e}")
                self.is_speaking = False
                time.sleep(0.1)
        logger.info("Audio queue processing stopped.")
        
    def _process_speech(self, audio_data: sr.AudioData):
        """Process speech input and get response from OpenAI"""
        try:
            # Convert audio to text using OpenAI Whisper
            logger.info("Converting speech to text using OpenAI Whisper...")
            wav_data = audio_data.get_wav_data()
            
            with io.BytesIO(wav_data) as audio_file:
                transcript = self.client.audio.transcriptions.create(
                    model="whisper-1", 
                    file=("audio.wav", audio_file)
                )
                
            recognized_text = transcript.text
            if not recognized_text:
                logger.info("No speech detected by Whisper")
                return
                
            logger.info(f"Recognized text: {recognized_text}")
            
            # Call transcription callback - this will be handled by the game
            if self.on_transcription:
                self.on_transcription(recognized_text)
                
            # Don't generate response here - let the game handle it
            # The game will call self.speak() when it wants to generate speech
            
        except Exception as e:
            logger.error(f"Error processing speech: {e}")
            if self.on_error:
                self.on_error(f"Speech processing error: {e}")
                
    def _get_openai_response(self, text):
        """Get response from OpenAI API"""
        try:
            response = self.client.chat.completions.create(
                model="gpt-4",
                messages=[
                    {
                        "role": "system",
                        "content": f"You are a {self.current_npc} in a game. Respond naturally and conversationally. Keep responses concise and engaging."
                    },
                    {"role": "user", "content": text}
                ],
                max_tokens=150,
                temperature=0.7
            )
            
            return response.choices[0].message.content
            
        except Exception as e:
            logger.error(f"Error getting OpenAI response: {e}")
            return None
            
    def _text_to_speech(self, text):
        """Convert text to speech using OpenAI's TTS API"""
        if not text or not self.client:
            return
            
        try:
            self.is_speaking = True
            self._update_status("Speaking...")
            
            voice_name = self.npc_voices.get(self.current_npc, "alloy")
            voice_settings = self.voice_settings.get(voice_name, {"speed": 1.0})
            
            api_response = self.client.audio.speech.create(
                model="tts-1",
                voice=voice_name,
                input=text,
                speed=voice_settings["speed"]
            )
            
            audio_bytes = api_response.content
            
            # Play audio from memory
            with io.BytesIO(audio_bytes) as audio_stream:
                data, samplerate = sf.read(audio_stream)
                
            sd.play(data, samplerate)
            sd.wait()
            
        except Exception as e:
            logger.error(f"Error in text-to-speech: {e}")
            if self.on_error:
                self.on_error(f"TTS error: {e}")
        finally:
            self.is_speaking = False
            self._update_status("Ready")
            
    def get_status(self):
        """Get current status"""
        if not self.is_running:
            return "Stopped"
        elif self.is_speaking:
            return "Speaking..."
        elif self.is_listening:
            return "Listening..."
        else:
            return "Ready"