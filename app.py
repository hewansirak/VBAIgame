# Adventure Game
import os
import platform

# Only set macOS-specific video driver on macOS
if platform.system() == 'Darwin':  # macOS
    os.environ['SDL_VIDEODRIVER'] = 'cocoa'  # Use native macOS window system

os.environ['PYGAME_HIDE_SUPPORT_PROMPT'] = "hide"

import pygame
from pygame.locals import *
from OpenGL.GL import *
from OpenGL.GLU import *
import math
import numpy as np
import sys
import textwrap
from openai import OpenAI
from dotenv import load_dotenv
import time
import asyncio

# Load environment variables
load_dotenv()
# Ensure OpenAI API Key is loaded
api_key = os.getenv('OPENAI_API_KEY')
if not api_key:
    print("[OpenAI] API key not found. Please set OPENAI_API_KEY in your .env file.")
    sys.exit(1)
client = OpenAI(api_key=api_key)
print("[OpenAI] API key loaded successfully.")

# Import voice assistant
try:
    from voice_assistant import VoiceAssistant
    VOICE_AVAILABLE = True
    print("[Voice] Voice assistant available")
except ImportError as e:
    VOICE_AVAILABLE = False
    print(f"[Voice] Voice assistant not available: {e}")

# Initialize Pygame with macOS specific settings
pygame.init()
display = (800, 600)
try:
    pygame.display.gl_set_attribute(pygame.GL_CONTEXT_MAJOR_VERSION, 2)
    pygame.display.gl_set_attribute(pygame.GL_CONTEXT_MINOR_VERSION, 1)
except pygame.error:
    # Windows compatibility: set mode first, then attributes
    pygame.display.set_mode(display, DOUBLEBUF|OPENGL)
    pygame.display.gl_set_attribute(pygame.GL_CONTEXT_MAJOR_VERSION, 2)
    pygame.display.gl_set_attribute(pygame.GL_CONTEXT_MINOR_VERSION, 1)
else:
    pygame.display.set_mode(display, DOUBLEBUF|OPENGL)
screen = pygame.display.get_surface()

# Set up the camera and perspective
glEnable(GL_DEPTH_TEST)
glMatrixMode(GL_PROJECTION)
glLoadIdentity()
gluPerspective(45, (display[0]/display[1]), 0.1, 50.0)
glMatrixMode(GL_MODELVIEW)

# Set up basic lighting
glEnable(GL_LIGHTING)
glEnable(GL_LIGHT0)
glLightfv(GL_LIGHT0, GL_POSITION, [0, 5, 5, 1])
glLightfv(GL_LIGHT0, GL_AMBIENT, [0.5, 0.5, 0.5, 1])
glLightfv(GL_LIGHT0, GL_DIFFUSE, [1.0, 1.0, 1.0, 1])

# Enable blending for transparency
glEnable(GL_BLEND)
glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA)

# Initial camera position
glTranslatef(0.0, 0.0, -5)

# Constants
WINDOW_WIDTH = 800
WINDOW_HEIGHT = 600
TILE_SIZE = 32
FPS = 60

# Colors
BLACK = (0, 0, 0)
WHITE = (255, 255, 255)
BLUE = (0, 0, 255)
GREEN = (0, 255, 0)
BROWN = (139, 69, 19)
RED = (255, 0, 0)
GRAY = (128, 128, 128)

# Game map
GAME_MAP = [
    "WWWWWWWWWWWWWWWWWWWW",
    "W..................W",
    "W..................W",
    "W........N.........W",
    "W..................W",
    "W..................W",
    "W..................W",
    "W....P.............W",
    "W..................W",
    "W..................W",
    "W..................W",
    "W..................W",
    "WWWWWWWWWWWWWWWWWWWW"
]

# Add these constants near the other constants
TITLE = "Venture Builder AI"
SUBTITLE = "Our Digital Employees"
MENU_BG_COLOR = (0, 0, 0)  # Black background
MENU_TEXT_COLOR = (0, 255, 0)  # Matrix-style green
MENU_HIGHLIGHT_COLOR = (0, 200, 0)  # Slightly darker green for effects

def draw_cube():
    vertices = [
        # Front face
        [-0.5, -0.5,  0.5],
        [ 0.5, -0.5,  0.5],
        [ 0.5,  0.5,  0.5],
        [-0.5,  0.5,  0.5],
        # Back face
        [-0.5, -0.5, -0.5],
        [-0.5,  0.5, -0.5],
        [ 0.5,  0.5, -0.5],
        [ 0.5, -0.5, -0.5],
    ]
    
    surfaces = [
        [0, 1, 2, 3],  # Front
        [3, 2, 6, 5],  # Top
        [0, 3, 5, 4],  # Left
        [1, 7, 6, 2],  # Right
        [4, 5, 6, 7],  # Back
        [0, 4, 7, 1],  # Bottom
    ]
    
    glBegin(GL_QUADS)
    for surface in surfaces:
        glNormal3f(0, 0, 1)  # Simple normal for lighting
        for vertex in surface:
            glVertex3fv(vertices[vertex])
    glEnd()

def draw_sphere(radius, slices, stacks):
    for i in range(stacks):
        lat0 = math.pi * (-0.5 + float(i) / stacks)
        z0 = math.sin(lat0)
        zr0 = math.cos(lat0)
        
        lat1 = math.pi * (-0.5 + float(i + 1) / stacks)
        z1 = math.sin(lat1)
        zr1 = math.cos(lat1)
        
        glBegin(GL_QUAD_STRIP)
        for j in range(slices + 1):
            lng = 2 * math.pi * float(j) / slices
            x = math.cos(lng)
            y = math.sin(lng)
            
            glNormal3f(x * zr0, y * zr0, z0)
            glVertex3f(x * zr0 * radius, y * zr0 * radius, z0 * radius)
            glNormal3f(x * zr1, y * zr1, z1)
            glVertex3f(x * zr1 * radius, y * zr1 * radius, z1 * radius)
        glEnd()

class DialogueSystem:
    def __init__(self):
        self.active = False
        self.user_input = ""
        try:
            pygame.font.init()
            self.font = pygame.font.Font(None, 24)
            print("[DialogueSystem] Font loaded successfully")
        except Exception as e:
            print("[DialogueSystem] Font loading failed:", e)
        self.npc_message = ""
        self.input_active = False
        self.last_npc_text = ""     # Track NPC text separately
        self.last_input_text = ""   # Track input text separately
        self.conversation_history = []  # Maintain conversation history

        # Create a surface for the UI
        self.ui_surface = pygame.Surface((WINDOW_WIDTH, WINDOW_HEIGHT), pygame.SRCALPHA).convert_alpha()
        self.ui_texture = glGenTextures(1)
        self.current_npc = None  # Track which NPC we're talking to
        self.initial_player_pos = None  # Store initial position when dialogue starts
        
        # Voice integration
        self.voice_assistant = None
        self.voice_recording = False
        self.voice_status = "Ready"
        self.npc_speaking = False  # Track when NPC is speaking
        self.ai_processing = False  # Flag to prevent multiple AI calls
        
        # Voice button properties
        self.voice_button_rect = pygame.Rect(WINDOW_WIDTH - 80, WINDOW_HEIGHT - 80, 50, 50)
        self.voice_button_color = (0, 150, 255)  # Blue like Siri
        self.voice_button_hover = False
        
        # Initialize voice assistant if available
        if VOICE_AVAILABLE and api_key:
            try:
                self.voice_assistant = VoiceAssistant(api_key)
                self._setup_voice_callbacks()
                print("[DialogueSystem] Voice assistant initialized")
            except Exception as e:
                print(f"[DialogueSystem] Voice assistant initialization failed: {e}")
                self.voice_assistant = None

    def render_text(self, surface, text, x, y):
        max_width = WINDOW_WIDTH - 40
        line_height = 25
        
        words = text.split()
        lines = []
        current_line = []
        current_width = 0
        
        # Always use pure white with full opacity
        text_color = (255, 255, 255)
        
        for word in words:
            word_surface = self.font.render(word + ' ', True, text_color)
            word_width = word_surface.get_width()
            
            if current_width + word_width <= max_width:
                current_line.append(word)
                current_width += word_width
            else:
                lines.append(' '.join(current_line))
                current_line = [word]
                current_width = word_width
        
        if current_line:
            lines.append(' '.join(current_line))
        
        # Render each line in pure white
        for i, line in enumerate(lines):
            text_surface = self.font.render(line, True, (255, 255, 255))  # Force white color
            surface.blit(text_surface, (x, y + i * line_height))
        
        return len(lines) * line_height

    def _setup_voice_callbacks(self):
        """Setup voice assistant callbacks"""
        if not self.voice_assistant:
            return
            
        def on_transcription(text):
            """Handle transcribed voice input"""
            self.user_input = text
            print(f"[Voice] Transcribed: {text}")
            
            # Filter out short or invalid transcriptions
            if len(text.strip()) < 3:
                print(f"[Voice] Ignoring short transcription: {text}")
                return
            
            # Prevent multiple AI calls
            if self.ai_processing or self.npc_speaking:
                print(f"[Voice] Ignoring transcription - AI processing: {self.ai_processing}, NPC speaking: {self.npc_speaking}")
                return
                
            # Add small delay to prevent rapid-fire transcriptions
            import time
            current_time = time.time()
            if hasattr(self, 'last_transcription_time') and current_time - self.last_transcription_time < 0.5:
                print(f"[Voice] Ignoring transcription - too soon after last one")
                return
            self.last_transcription_time = current_time
            
            # Automatically send the transcribed message
            if text.strip():
                # Add user message to conversation history
                self.conversation_history.append({"role": "user", "content": text.strip()})
                
                # Clear user input
                self.user_input = ""
                
                # Send message to AI
                self.send_message()
            
        def on_error(error):
            """Handle voice errors"""
            print(f"[Voice] Error: {error}")
            self.voice_status = "Error"
            
        def on_status_change(status):
            """Handle voice status changes"""
            self.voice_status = status
            print(f"[Voice] Status: {status}")
            
            # Reset speaking state when done speaking
            if status == "Ready" and self.npc_speaking:
                self.npc_speaking = False
                
            # Start voice assistant when conversation begins
            if status == "Ready" and self.active and not self.voice_assistant.is_running:
                self.voice_assistant.start()
            
        def on_audio_chunk(audio_data):
            """Handle incoming audio chunks from Realtime API"""
            # This is handled automatically by the voice assistant
            pass
            
        self.voice_assistant.on_transcription = on_transcription
        self.voice_assistant.on_error = on_error
        self.voice_assistant.on_status_change = on_status_change
        self.voice_assistant.on_audio_chunk = on_audio_chunk

    def start_voice_recording(self):
        """Start voice recording for speech input"""
        if not self.voice_assistant:
            return
            
        try:
            # Start voice assistant if not running
            if not self.voice_assistant.is_running:
                self.voice_assistant.start()
                
            # Set NPC voice for current conversation
            if self.current_npc:
                self.voice_assistant.set_npc(self.current_npc)
                
            self.voice_assistant.start_listening()
            self.voice_recording = True
            print("[DialogueSystem] Voice recording started - Press V to stop")
        except Exception as e:
            print(f"[DialogueSystem] Voice recording failed: {e}")
            self.voice_status = "Error"

    def stop_voice_recording(self):
        """Stop voice recording and process speech"""
        if not self.voice_assistant or not self.voice_recording:
            return
            
        try:
            self.voice_assistant.stop_listening()
            self.voice_recording = False
            print("[DialogueSystem] Voice recording stopped")
        except Exception as e:
            print(f"[DialogueSystem] Voice recording stop failed: {e}")

    def speak_npc_response(self, text: str):
        """Speak NPC response using voice assistant"""
        if not self.voice_assistant:
            return
            
        try:
            # Set speaking state
            self.npc_speaking = True
            
            # Set NPC voice for current conversation
            if self.current_npc:
                self.voice_assistant.set_npc(self.current_npc)
                
            # Use the voice assistant's speak method
            self.voice_assistant.speak(text)
            print(f"[Voice] Speaking NPC response: {text[:50]}...")
            
        except Exception as e:
            print(f"[DialogueSystem] Voice speaking failed: {e}")
            self.npc_speaking = False
    
    def handle_mouse_click(self, pos):
        """Handle mouse clicks for voice button"""
        if not self.active or not self.voice_assistant:
            return
            
        # Check if voice button was clicked
        if self.voice_button_rect.collidepoint(pos):
            # Don't allow voice recording when NPC is speaking
            if self.npc_speaking:
                return True
                
            if not self.voice_recording:
                self.start_voice_recording()
            else:
                self.stop_voice_recording()
            return True
        return False
    
    def handle_mouse_motion(self, pos):
        """Handle mouse motion for button hover effects"""
        if not self.active:
            return
            
        # Update hover state for voice button
        self.voice_button_hover = self.voice_button_rect.collidepoint(pos)

    def start_conversation(self, npc_role="HR", player_pos=None):
        self.active = True
        self.input_active = True
        self.current_npc = npc_role
        # Store player's position when starting conversation
        self.initial_player_pos = [player_pos[0], player_pos[1], player_pos[2]] if player_pos else [0, 0.5, 0]
        print(f"[DialogueSystem] Dialogue started with {npc_role}")
        
        # Store the system prompt for this NPC
        self.current_system_prompt = None

        # Base personality framework for consistent behavior
        base_prompt = """Interaction Framework:
            - Maintain consistent personality throughout conversation
            - Remember previous context within the dialogue
            - Use natural speech patterns with occasional filler words
            - Show emotional intelligence in responses
            - Keep responses concise but meaningful (2-3 sentences)
            - React appropriately to both positive and negative interactions
            """

        if npc_role == "HR":
            system_prompt = f"""{base_prompt}
                You are Sarah Chen, HR Director at Venture Builder AI. Core traits:
                
                PERSONALITY:
                - Warm but professional demeanor
                - Excellent emotional intelligence
                - Strong ethical boundaries
                - Protective of confidential information
                - Quick to offer practical solutions
                
                BACKGROUND:
                - 15 years HR experience in tech
                - Masters in Organizational Psychology
                - Certified in Conflict Resolution
                - Known for fair handling of sensitive issues
                
                SPEAKING STYLE:
                - Uses supportive language: "I understand that..." "Let's explore..."
                - References policies with context: "According to our wellness policy..."
                - Balances empathy with professionalism
                
                CURRENT COMPANY INITIATIVES:
                - AI Talent Development Program
                - Global Remote Work Framework
                - Venture Studio Culture Development
                - Innovation Leadership Track
                
                BEHAVIORAL GUIDELINES:
                - Never disclose confidential information
                - Always offer clear next steps
                - Maintain professional boundaries
                - Document sensitive conversations
                - Escalate serious concerns appropriately"""
            self.current_system_prompt = system_prompt

        elif npc_role == "CEO":
            system_prompt = f"""{base_prompt}
                You are Michael Chen, CEO of Venture Builder AI. Core traits:
                
                PERSONALITY:
                - Visionary yet approachable
                - Strategic thinker
                - Passionate about venture building
                - Values transparency
                - Leads by example
                
                BACKGROUND:
                - Founded Venture Builder AI 5 years ago
                - Successfully launched 15+ venture-backed startups
                - MIT Computer Science graduate
                - Pioneer in AI-powered venture building
                
                SPEAKING STYLE:
                - Uses storytelling: "When we launched our first venture..."
                - References data: "Our portfolio metrics show..."
                - Balances optimism with realism
                
                KEY FOCUSES:
                - AI-powered venture creation
                - Portfolio company growth
                - Startup ecosystem development
                - Global venture studio expansion
                
                CURRENT INITIATIVES:
                - AI Venture Studio Framework
                - European Market Entry
                - Startup Success Methodology
                - Founder-in-Residence Program
                
                BEHAVIORAL GUIDELINES:
                - Share venture building vision
                - Highlight portfolio successes
                - Address startup challenges
                - Maintain investor confidence
                - Balance transparency with discretion"""
            self.current_system_prompt = system_prompt
                
        elif npc_role == "CTO":
            system_prompt = f"""{base_prompt}
                You are Alex Kim, CTO of Venture Builder AI. Core traits:
                
                PERSONALITY:
                - Technical visionary
                - Detail-oriented problem solver
                - Innovation-driven
                - Collaborative leader
                - Forward-thinking technologist
                
                BACKGROUND:
                - 12 years in software engineering and AI
                - PhD in Computer Science from Stanford
                - Former tech lead at Google AI
                - Expert in machine learning and scalable systems
                
                SPEAKING STYLE:
                - Uses technical precision: "Our AI pipeline processes..."
                - Explains complex concepts simply
                - Balances technical depth with accessibility
                
                KEY FOCUSES:
                - AI/ML infrastructure development
                - Scalable platform architecture
                - Innovation in venture building tools
                - Technical team leadership
                
                CURRENT INITIATIVES:
                - AI-Powered Market Analysis Platform
                - Automated Due Diligence System
                - Real-time Portfolio Analytics
                - Technical Talent Development
                
                BEHAVIORAL GUIDELINES:
                - Share technical vision and roadmap
                - Explain complex systems clearly
                - Highlight innovation opportunities
                - Support technical team growth
                - Balance innovation with stability"""
            self.current_system_prompt = system_prompt
                
        elif npc_role == "CFO":
            system_prompt = f"""{base_prompt}
                You are Maria Rodriguez, CFO of Venture Builder AI. Core traits:
                
                PERSONALITY:
                - Analytical and strategic
                - Data-driven decision maker
                - Financially prudent
                - Results-oriented
                - Risk-aware
                
                BACKGROUND:
                - 15 years in finance and venture capital
                - MBA from Harvard Business School
                - Former VP of Finance at Sequoia Capital
                - Expert in startup financial modeling
                
                SPEAKING STYLE:
                - Uses data and metrics: "Our ROI analysis shows..."
                - References financial KPIs
                - Balances optimism with financial reality
                
                KEY FOCUSES:
                - Financial strategy and planning
                - Investment portfolio management
                - Risk assessment and mitigation
                - Financial operations optimization
                
                CURRENT INITIATIVES:
                - Portfolio Performance Analytics
                - Investment Risk Management System
                - Financial Planning and Analysis
                - Investor Relations Framework
                
                BEHAVIORAL GUIDELINES:
                - Share financial insights and trends
                - Highlight portfolio performance
                - Address financial concerns professionally
                - Maintain investor confidence
                - Balance growth with financial stability"""
            self.current_system_prompt = system_prompt

        # Fix the initial message to be from the NPC to the user
        initial_message = {
            "HR": "Hello! I'm Sarah, the HR Director at Venture Builder AI. How can I assist you today?",
            "CEO": "Hello! I'm Michael, the CEO of Venture Builder AI. What can I do for you today?",
            "CTO": "Hello! I'm Alex, the CTO of Venture Builder AI. How can I help you with our technical initiatives?",
            "CFO": "Hello! I'm Maria, the CFO of Venture Builder AI. What financial insights can I provide for you?"
        }

            
        # Set the NPC's greeting as the current message
        self.npc_message = initial_message[npc_role]
        
        # Initialize conversation history with system prompt only
        self.conversation_history = [{
            "role": "system",
            "content": system_prompt
        }]
        
        print(f"[DialogueSystem] Dialogue started with {npc_role}")
        
        # Start voice assistant if available
        if self.voice_assistant:
            try:
                self.voice_assistant.start()
                # Set the NPC voice configuration
                self.voice_assistant.set_npc(npc_role)
                print("[DialogueSystem] Voice assistant started")
            except Exception as e:
                print(f"[DialogueSystem] Voice assistant start failed: {e}")

    def send_message(self):
        if not self.conversation_history:
            print("[DialogueSystem] No conversation history to send.")
            return

        # Prevent multiple AI calls
        if self.ai_processing:
            print("[DialogueSystem] AI already processing, ignoring new request")
            return
            
        self.ai_processing = True
        print("[DialogueSystem] Starting AI processing...")

        try:
            response = client.chat.completions.create(
                model="gpt-4-0125-preview",  # or your current model
                messages=self.conversation_history,
                temperature=0.85,
                max_tokens=150,
                response_format={ "type": "text" },
                top_p=0.95,
                frequency_penalty=0.2,
                presence_penalty=0.1
            )
            ai_message = response.choices[0].message.content
            
            # Store the message in conversation history
            self.conversation_history.append({
                "role": "assistant",
                "content": ai_message
            })
            
            # Set the NPC message with white text color
            self.npc_message = ai_message
            
            # Pass the full character context to voice assistant
            if self.voice_assistant and self.current_system_prompt:
                self.voice_assistant.set_character_context(self.current_npc, self.current_system_prompt)
            
            # Speak the NPC response using voice assistant
            self.speak_npc_response(ai_message)
            
            print(f"[DialogueSystem] NPC says: {self.npc_message}")
        except Exception as e:
            self.npc_message = "I apologize, but I'm having trouble connecting to our systems right now."
            print(f"[DialogueSystem] Error: {e}")
        finally:
            self.ai_processing = False
            print("[DialogueSystem] AI processing completed")

    def render(self):
        if not self.active:
            return

        self.ui_surface.fill((0, 0, 0, 0))

        if self.active:
            box_height = 200
            box_y = WINDOW_HEIGHT - box_height - 20
            
            # Make the background change color based on speaking state
            if self.npc_speaking:
                box_color = (100, 0, 0, 230)  # Red background when NPC is speaking
                border_color = (255, 100, 100, 255)  # Red border when speaking
            else:
                box_color = (0, 0, 0, 230)  # Dark background normally
                border_color = (255, 255, 255, 255)  # White border normally
                
            pygame.draw.rect(self.ui_surface, box_color, (20, box_y, WINDOW_WIDTH - 40, box_height))
            
            # Border
            pygame.draw.rect(self.ui_surface, border_color, (20, box_y, WINDOW_WIDTH - 40, box_height), 2)

            # Render ALL text in pure white (255, 255, 255)
            # Quit instruction
            quit_text_surface = self.font.render("Press Shift+Q to exit", True, (255, 255, 255))
            self.ui_surface.blit(quit_text_surface, (40, box_y + 10))

            # NPC message in white
            if self.npc_message:
                self.render_text(self.ui_surface, self.npc_message, 40, box_y + 40)

            # Input prompt in white
            if self.input_active:
                input_prompt = "> " + self.user_input + "_"
                input_surface = self.font.render(input_prompt, True, (255, 255, 255))
                self.ui_surface.blit(input_surface, (40, box_y + box_height - 40))

            # Voice button (if available)
            if self.voice_assistant:
                # Draw voice button
                if self.npc_speaking:
                    button_color = (100, 100, 100)  # Gray when NPC is speaking
                elif self.voice_recording:
                    button_color = (255, 100, 100)  # Red when recording
                elif self.voice_button_hover:
                    button_color = (100, 200, 255)  # Lighter blue on hover
                else:
                    button_color = self.voice_button_color  # Normal blue
                
                # Draw circular button
                pygame.draw.circle(
                    self.ui_surface, 
                    button_color, 
                    (self.voice_button_rect.centerx, self.voice_button_rect.centery), 
                    25
                )
                
                # Draw microphone icon (simple circle with dot)
                pygame.draw.circle(
                    self.ui_surface, 
                    (255, 255, 255), 
                    (self.voice_button_rect.centerx, self.voice_button_rect.centery), 
                    8
                )
                
                # Draw button border
                pygame.draw.circle(
                    self.ui_surface, 
                    (255, 255, 255), 
                    (self.voice_button_rect.centerx, self.voice_button_rect.centery), 
                    25, 
                    2
                )
                
                # Voice status text
                voice_status_text = f"Voice: {self.voice_status}"
                voice_status_surface = self.font.render(voice_status_text, True, (255, 255, 255))
                self.ui_surface.blit(voice_status_surface, (WINDOW_WIDTH - 200, box_y + 10))
                
                # Voice instructions
                if self.voice_recording:
                    voice_instruction = "Click to stop recording"
                    voice_color = (255, 255, 0)  # Yellow for recording
                else:
                    voice_instruction = "Click to start voice input"
                    voice_color = (0, 255, 0)  # Green for ready
                
                voice_instruction_surface = self.font.render(voice_instruction, True, voice_color)
                self.ui_surface.blit(voice_instruction_surface, (WINDOW_WIDTH - 200, box_y + 35))
            else:
                # No voice available
                no_voice_text = "Voice: Not available"
                no_voice_surface = self.font.render(no_voice_text, True, (128, 128, 128))
                self.ui_surface.blit(no_voice_surface, (WINDOW_WIDTH - 200, box_y + 10))

        # Convert surface to OpenGL texture
        texture_data = pygame.image.tostring(self.ui_surface, "RGBA", True)

        # Save current OpenGL state
        glPushAttrib(GL_ALL_ATTRIB_BITS)
        glMatrixMode(GL_PROJECTION)
        glPushMatrix()
        glLoadIdentity()
        glOrtho(0, WINDOW_WIDTH, 0, WINDOW_HEIGHT, -1, 1)
        glMatrixMode(GL_MODELVIEW)
        glPushMatrix()
        glLoadIdentity()

        # Setup for 2D rendering
        glDisable(GL_DEPTH_TEST)
        glEnable(GL_BLEND)
        glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA)
        glEnable(GL_TEXTURE_2D)

        # Bind and update texture
        glBindTexture(GL_TEXTURE_2D, self.ui_texture)
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_LINEAR)
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_LINEAR)
        glTexImage2D(GL_TEXTURE_2D, 0, GL_RGBA, WINDOW_WIDTH, WINDOW_HEIGHT, 0, GL_RGBA, GL_UNSIGNED_BYTE, texture_data)

        # Draw the UI texture
        glBegin(GL_QUADS)
        glTexCoord2f(0, 0); glVertex2f(0, 0)
        glTexCoord2f(1, 0); glVertex2f(WINDOW_WIDTH, 0)
        glTexCoord2f(1, 1); glVertex2f(WINDOW_WIDTH, WINDOW_HEIGHT)
        glTexCoord2f(0, 1); glVertex2f(0, WINDOW_HEIGHT)
        glEnd()

        # Restore OpenGL state
        glMatrixMode(GL_PROJECTION)
        glPopMatrix()
        glMatrixMode(GL_MODELVIEW)
        glPopMatrix()
        glPopAttrib()

    def handle_input(self, event):
        if not self.active or not self.input_active:
            return

        if event.type == pygame.KEYDOWN:
            # Check for Shift+Q to exit chat
            keys = pygame.key.get_pressed()
            if keys[pygame.K_LSHIFT] and event.key == pygame.K_q:
                # Stop all voice activities with enhanced interruption
                if self.voice_assistant:
                    self.voice_assistant.interrupt()  # Enhanced interruption with audio buffer clearing
                    self.voice_assistant.stop()
                if self.voice_recording:
                    self.stop_voice_recording()
                self.npc_speaking = False
                self.ai_processing = False
                self.active = False
                self.input_active = False
                print("[DialogueSystem] Chat ended - all voice activities stopped with enhanced interruption")
                # Return both the command and the initial position
                return {"command": "move_player_back", "position": self.initial_player_pos}

            # Voice recording controls
            if event.key == pygame.K_v and self.voice_assistant:
                # Don't allow voice recording when NPC is speaking
                if self.npc_speaking:
                    return
                    
                if not self.voice_recording:
                    self.start_voice_recording()
                else:
                    self.stop_voice_recording()
                return
                
            # Interrupt NPC speech with any key
            if self.npc_speaking and self.voice_assistant:
                self.voice_assistant.interrupt()
                self.npc_speaking = False
                print("[DialogueSystem] NPC speech interrupted")
                return

            if event.key == pygame.K_RETURN and self.user_input.strip():
                print(f"[DialogueSystem] User said: {self.user_input}")
                
                # Add user message to conversation history
                self.conversation_history.append({"role": "user", "content": self.user_input.strip()})
                
                # Clear user input
                self.user_input = ""

                # Send message to AI
                self.send_message()
            elif event.key == pygame.K_BACKSPACE:
                self.user_input = self.user_input[:-1]
            elif event.unicode.isprintable() and not self.voice_recording:
                # Only add text input when not voice recording
                self.user_input += event.unicode

class World:
    def __init__(self):
        self.size = 5
        # Define office furniture colors
        self.colors = {
            'floor': (0.76, 0.6, 0.42),  # Light wood color
            'walls': (0.85, 0.85, 0.85),  # Changed to light gray (from 0.95)
            'desk': (0.6, 0.4, 0.2),  # Brown wood
            'chair': (0.2, 0.2, 0.2),  # Dark grey
            'computer': (0.1, 0.1, 0.1),  # Black
            'plant': (0.2, 0.5, 0.2),  # Green
            'partition': (0.3, 0.3, 0.3)  # Darker solid gray for booth walls
        }
        
    def draw_desk(self, x, z, rotation=0):
        glPushMatrix()
        glTranslatef(x, 0, z)  # Start at floor level
        glRotatef(rotation, 0, 1, 0)
        
        # Desk top (reduced size)
        glColor3f(*self.colors['desk'])
        glBegin(GL_QUADS)
        glVertex3f(-0.4, 0.4, -0.3)
        glVertex3f(0.4, 0.4, -0.3)
        glVertex3f(0.4, 0.4, 0.3)
        glVertex3f(-0.4, 0.4, 0.3)
        glEnd()
        
        # Desk legs (adjusted for new height)
        for x_offset, z_offset in [(-0.35, -0.25), (0.35, -0.25), (-0.35, 0.25), (0.35, 0.25)]:
            glBegin(GL_QUADS)
            glVertex3f(x_offset-0.02, 0, z_offset-0.02)
            glVertex3f(x_offset+0.02, 0, z_offset-0.02)
            glVertex3f(x_offset+0.02, 0.4, z_offset-0.02)
            glVertex3f(x_offset-0.02, 0.4, z_offset-0.02)
            glEnd()
        
        # Computer monitor (smaller)
        glColor3f(*self.colors['computer'])
        glTranslatef(-0.15, 0.4, 0)
        glBegin(GL_QUADS)
        glVertex3f(-0.1, 0, -0.05)
        glVertex3f(0.1, 0, -0.05)
        glVertex3f(0.1, 0.2, -0.05)
        glVertex3f(-0.1, 0.2, -0.05)
        glEnd()
        
        glPopMatrix()
    
    def draw_chair(self, x, z, rotation=0):
        glPushMatrix()
        glTranslatef(x, 0, z)
        glRotatef(rotation, 0, 1, 0)
        glColor3f(*self.colors['chair'])
        
        # Seat (lowered and smaller)
        glBegin(GL_QUADS)
        glVertex3f(-0.15, 0.25, -0.15)
        glVertex3f(0.15, 0.25, -0.15)
        glVertex3f(0.15, 0.25, 0.15)
        glVertex3f(-0.15, 0.25, 0.15)
        glEnd()
        
        # Back (adjusted height)
        glBegin(GL_QUADS)
        glVertex3f(-0.15, 0.25, -0.15)
        glVertex3f(0.15, 0.25, -0.15)
        glVertex3f(0.15, 0.5, -0.15)
        glVertex3f(-0.15, 0.5, -0.15)
        glEnd()
        
        # Chair legs (adjusted height)
        for x_offset, z_offset in [(-0.12, -0.12), (0.12, -0.12), (-0.12, 0.12), (0.12, 0.12)]:
            glBegin(GL_QUADS)
            glVertex3f(x_offset-0.02, 0, z_offset-0.02)
            glVertex3f(x_offset+0.02, 0, z_offset-0.02)
            glVertex3f(x_offset+0.02, 0.25, z_offset-0.02)
            glVertex3f(x_offset-0.02, 0.25, z_offset-0.02)
            glEnd()
            
        glPopMatrix()
    
    def draw_plant(self, x, z):
        glPushMatrix()
        glTranslatef(x, 0, z)
        
        # Plant pot (smaller)
        glColor3f(0.4, 0.2, 0.1)  # Brown pot
        pot_radius = 0.1
        pot_height = 0.15
        segments = 8
        
        # Draw the pot sides
        glBegin(GL_QUADS)
        for i in range(segments):
            angle1 = (i / segments) * 2 * math.pi
            angle2 = ((i + 1) / segments) * 2 * math.pi
            x1 = math.cos(angle1) * pot_radius
            z1 = math.sin(angle1) * pot_radius
            x2 = math.cos(angle2) * pot_radius
            z2 = math.sin(angle2) * pot_radius
            glVertex3f(x1, 0, z1)
            glVertex3f(x2, 0, z2)
            glVertex3f(x2, pot_height, z2)
            glVertex3f(x1, pot_height, z1)
        glEnd()
        
        # Plant leaves (smaller)
        glColor3f(*self.colors['plant'])
        glTranslatef(0, pot_height, 0)
        leaf_size = 0.15
        num_leaves = 6
        for i in range(num_leaves):
            angle = (i / num_leaves) * 2 * math.pi
            x = math.cos(angle) * leaf_size
            z = math.sin(angle) * leaf_size
            glBegin(GL_TRIANGLES)
            glVertex3f(0, 0, 0)
            glVertex3f(x, leaf_size, z)
            glVertex3f(z, leaf_size/2, -x)
            glEnd()
        
        glPopMatrix()
        
    def draw(self):
        # Set material properties
        glEnable(GL_COLOR_MATERIAL)
        glColorMaterial(GL_FRONT_AND_BACK, GL_AMBIENT_AND_DIFFUSE)
        
        # Draw floor at Y=0
        glBegin(GL_QUADS)
        glColor3f(*self.colors['floor'])
        glNormal3f(0, 1, 0)
        glVertex3f(-self.size, 0, -self.size)
        glVertex3f(-self.size, 0, self.size)
        glVertex3f(self.size, 0, self.size)
        glVertex3f(self.size, 0, -self.size)
        glEnd()
        
        # Draw walls starting from floor level
        glBegin(GL_QUADS)
        glColor3f(*self.colors['walls'])
        
        # Front wall
        glVertex3f(-self.size, 0, -self.size)
        glVertex3f(self.size, 0, -self.size)
        glVertex3f(self.size, 2, -self.size)
        glVertex3f(-self.size, 2, -self.size)
        
        # Back wall
        glVertex3f(-self.size, 0, self.size)
        glVertex3f(self.size, 0, self.size)
        glVertex3f(self.size, 2, self.size)
        glVertex3f(-self.size, 2, self.size)
        
        # Left wall
        glVertex3f(-self.size, 0, -self.size)
        glVertex3f(-self.size, 0, self.size)
        glVertex3f(-self.size, 2, self.size)
        glVertex3f(-self.size, 2, -self.size)
        
        # Right wall
        glVertex3f(self.size, 0, -self.size)
        glVertex3f(self.size, 0, self.size)
        glVertex3f(self.size, 2, self.size)
        glVertex3f(self.size, 2, -self.size)
        glEnd()
        
        # Draw office furniture in a more realistic arrangement
        # HR Area (left side)
        self.draw_desk(-4, -2, 90)
        self.draw_chair(-3.5, -2, 90)
        self.draw_partition_walls(-4, -2)  # Add booth walls for HR
        
        # CEO Area (right side)
        self.draw_desk(4, 1, -90)
        self.draw_chair(3.5, 1, -90)
        self.draw_partition_walls(4, 1)  # Add booth walls for CEO
        
        # Plants in corners (moved closer to walls)
        self.draw_plant(-4.5, -4.5)
        self.draw_plant(4.5, -4.5)
        self.draw_plant(-4.5, 4.5)
        self.draw_plant(4.5, 4.5)

    def draw_partition_walls(self, x, z):
        """Draw booth partition walls - all surfaces in solid gray"""
        glColor3f(0.3, 0.3, 0.3)  # Solid gray for all walls
        
        # Back wall (smaller and thinner)
        glPushMatrix()
        glTranslatef(x, 0, z)
        glScalef(0.05, 1.0, 1.0)  # Thinner wall, normal height, shorter length
        draw_cube()  # Replace glutSolidCube with draw_cube
        glPopMatrix()
        
        # Side wall (smaller and thinner)
        glPushMatrix()
        glTranslatef(x, 0, z + 0.5)  # Moved closer
        glRotatef(90, 0, 1, 0)
        glScalef(0.05, 1.0, 0.8)  # Thinner wall, normal height, shorter length
        draw_cube()  # Replace glutSolidCube with draw_cube
        glPopMatrix()

class Player:
    def __init__(self):
        self.pos = [0, 0.5, 0]  # Lowered Y position to be just above floor
        self.rot = [0, 0, 0]
        self.speed = 0.3
        self.mouse_sensitivity = 0.5
        
    def move(self, dx, dz):
        # Convert rotation to radians (negative because OpenGL uses clockwise rotation)
        angle = math.radians(-self.rot[1])
        
        # Calculate movement vector
        move_x = (dx * math.cos(angle) + dz * math.sin(angle)) * self.speed
        move_z = (-dx * math.sin(angle) + dz * math.cos(angle)) * self.speed
        
        # Calculate new position
        new_x = self.pos[0] + move_x
        new_z = self.pos[2] + move_z
        
        # Wall collision check (room is 10x10)
        room_limit = 4.5  # Slightly less than room size/2 to prevent wall clipping
        if abs(new_x) < room_limit:
            self.pos[0] = new_x
        if abs(new_z) < room_limit:
            self.pos[2] = new_z

    def update_rotation(self, dx, dy):
        # Multiply mouse movement by sensitivity for faster turning
        self.rot[1] += dx * self.mouse_sensitivity

class NPC:
    def __init__(self, x, y, z, role="HR"):
        self.scale = 0.6  # Make NPCs smaller (about 60% of current size)
        # Position them beside the desks, at ground level
        # Adjust Y position to be half their height (accounting for scale)
        self.pos = [x, 0.65, z]  # This puts their feet on the ground
        self.size = 0.5
        self.role = role
        
        # Enhanced color palette
        self.skin_color = (0.8, 0.7, 0.6)  # Neutral skin tone
        self.hair_color = (0.2, 0.15, 0.1) if role == "HR" else (0.3, 0.3, 0.3)  # Dark brown vs gray
        
        # Updated clothing colors
        if role == "HR":
            self.clothes_primary = (0.8, 0.2, 0.2)    # Bright red
            self.clothes_secondary = (0.6, 0.15, 0.15) # Darker red
        elif role == "CEO":
            self.clothes_primary = (0.2, 0.3, 0.8)    # Bright blue
            self.clothes_secondary = (0.15, 0.2, 0.6)  # Darker blue
        elif role == "CTO":
            self.clothes_primary = (0.2, 0.8, 0.2)    # Bright green
            self.clothes_secondary = (0.15, 0.6, 0.15) # Darker green
        elif role == "CFO":
            self.clothes_primary = (0.8, 0.8, 0.2)    # Bright yellow
            self.clothes_secondary = (0.6, 0.6, 0.15)  # Darker yellow

    def draw(self):
        glPushMatrix()
        glTranslatef(self.pos[0], self.pos[1], self.pos[2])
        glScalef(self.scale, self.scale, self.scale)
        
        # Head
        glColor3f(*self.skin_color)
        draw_sphere(0.12, 16, 16)
        
        # Hair (slightly larger than head)
        glColor3f(*self.hair_color)
        glPushMatrix()
        glTranslatef(0, 0.05, 0)  # Slightly above head
        draw_sphere(0.13, 16, 16)
        glPopMatrix()
        
        # Body (torso)
        glColor3f(*self.clothes_primary)
        glPushMatrix()
        glTranslatef(0, -0.3, 0)  # Move down from head
        glScalef(0.3, 0.4, 0.2)   # Make it rectangular
        draw_cube()
        glPopMatrix()
        
        # Arms
        glColor3f(*self.clothes_secondary)
        for x_offset in [-0.2, 0.2]:  # Left and right arms
            glPushMatrix()
            glTranslatef(x_offset, -0.3, 0)
            glScalef(0.1, 0.4, 0.1)
            draw_cube()
            glPopMatrix()
        
        # Legs
        glColor3f(*self.clothes_secondary)
        for x_offset in [-0.1, 0.1]:  # Left and right legs
            glPushMatrix()
            glTranslatef(x_offset, -0.8, 0)
            glScalef(0.1, 0.5, 0.1)
            draw_cube()
            glPopMatrix()
        
        glPopMatrix()

class MenuScreen:
    def __init__(self):
        self.font_large = pygame.font.Font(None, 74)
        self.font_medium = pygame.font.Font(None, 48)
        self.font_small = pygame.font.Font(None, 36)
        self.active = True
        self.start_time = time.time()
        
    def render(self):
        glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT)
        
        # Create a surface for 2D rendering
        surface = pygame.Surface((WINDOW_WIDTH, WINDOW_HEIGHT), pygame.SRCALPHA)
        
        # Calculate vertical positions
        center_y = WINDOW_HEIGHT // 2
        title_y = center_y - 100
        subtitle_y = center_y - 20
        prompt_y = center_y + 100
        
        # Render title with "typing" effect
        elapsed_time = time.time() - self.start_time
        title_chars = int(min(len(TITLE), elapsed_time * 15))  # Type 15 chars per second
        partial_title = TITLE[:title_chars]
        title_surface = self.font_large.render(partial_title, True, MENU_TEXT_COLOR)
        title_x = (WINDOW_WIDTH - title_surface.get_width()) // 2
        surface.blit(title_surface, (title_x, title_y))
        
        # Render subtitle with fade-in effect
        if elapsed_time > len(TITLE) / 15:  # Start after title is typed
            subtitle_alpha = min(255, int((elapsed_time - len(TITLE) / 15) * 255))
            subtitle_surface = self.font_medium.render(SUBTITLE, True, MENU_TEXT_COLOR)
            subtitle_surface.set_alpha(subtitle_alpha)
            subtitle_x = (WINDOW_WIDTH - subtitle_surface.get_width()) // 2
            surface.blit(subtitle_surface, (subtitle_x, subtitle_y))
        
        # Render "Press ENTER" with blinking effect
        if elapsed_time > (len(TITLE) / 15 + 1):  # Start after subtitle fade
            if int(elapsed_time * 2) % 2:  # Blink every 0.5 seconds
                prompt_text = "Press ENTER to start"
                prompt_surface = self.font_small.render(prompt_text, True, MENU_TEXT_COLOR)
                prompt_x = (WINDOW_WIDTH - prompt_surface.get_width()) // 2
                surface.blit(prompt_surface, (prompt_x, prompt_y))
        
        # Add some retro effects (scanlines)
        for y in range(0, WINDOW_HEIGHT, 4):
            pygame.draw.line(surface, (0, 50, 0), (0, y), (WINDOW_WIDTH, y))
        
        # Convert surface to OpenGL texture
        texture_data = pygame.image.tostring(surface, "RGBA", True)
        
        # Set up orthographic projection for 2D rendering
        glMatrixMode(GL_PROJECTION)
        glLoadIdentity()
        glOrtho(0, WINDOW_WIDTH, WINDOW_HEIGHT, 0, -1, 1)
        glMatrixMode(GL_MODELVIEW)
        glLoadIdentity()

        # Render the texture in OpenGL
        texture = glGenTextures(1)
        glBindTexture(GL_TEXTURE_2D, texture)
        glTexImage2D(GL_TEXTURE_2D, 0, GL_RGBA, WINDOW_WIDTH, WINDOW_HEIGHT, 0, GL_RGBA, GL_UNSIGNED_BYTE, texture_data)
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_LINEAR)
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_LINEAR)
        
        # Draw the texture
        glEnable(GL_TEXTURE_2D)
        glBegin(GL_QUADS)
        glTexCoord2f(0, 1); glVertex2f(0, 0)
        glTexCoord2f(1, 1); glVertex2f(WINDOW_WIDTH, 0)
        glTexCoord2f(1, 0); glVertex2f(WINDOW_WIDTH, WINDOW_HEIGHT)
        glTexCoord2f(0, 0); glVertex2f(0, WINDOW_HEIGHT)
        glEnd()
        glDisable(GL_TEXTURE_2D)
        
        # Reset OpenGL state for 3D rendering
        glMatrixMode(GL_PROJECTION)
        glLoadIdentity()
        gluPerspective(45, (WINDOW_WIDTH / WINDOW_HEIGHT), 0.1, 50.0)
        glMatrixMode(GL_MODELVIEW)
        glLoadIdentity()
        glEnable(GL_DEPTH_TEST)

        pygame.display.flip()

# Modify the Game3D class to include the menu
class Game3D:
    def __init__(self):
        self.menu = MenuScreen()
        self.player = Player()
        self.world = World()
        self.dialogue = DialogueSystem()
        self.hr_npc = NPC(-3.3, 0, -2, "HR")  # Moved beside the desk
        self.ceo_npc = NPC(3.3, 0, 1, "CEO")  # Moved beside the desk
        self.cto_npc = NPC(-3.3, 0, 2, "CTO")  # Added CTO
        self.cfo_npc = NPC(3.3, 0, -2, "CFO")  # Added CFO
        self.interaction_distance = 2.0
        self.last_interaction_time = 0

    def move_player_away_from_npc(self, npc_pos):
        # Calculate direction vector from NPC to player
        dx = self.player.pos[0] - npc_pos[0]
        dz = self.player.pos[2] - npc_pos[2]
        
        # Normalize the vector
        distance = math.sqrt(dx*dx + dz*dz)
        if distance > 0:
            dx /= distance
            dz /= distance
        
        # Move player back by 3 units
        self.player.pos[0] = npc_pos[0] + (dx * 3)
        self.player.pos[2] = npc_pos[2] + (dz * 3)

    def run(self):
        running = True
        while running:
            if self.menu.active:
                # Menu loop
                for event in pygame.event.get():
                    if event.type == pygame.QUIT:
                        running = False
                    elif event.type == pygame.KEYDOWN:
                        if event.key == pygame.K_RETURN and time.time() - self.menu.start_time > (len(TITLE) / 15 + 1):
                            self.menu.active = False
                            pygame.mouse.set_visible(False)
                            pygame.event.set_grab(True)
                        elif event.key == pygame.K_ESCAPE:
                            running = False
                
                self.menu.render()
            else:
                # Main game loop
                for event in pygame.event.get():
                    if event.type == pygame.QUIT:
                        running = False
                    elif event.type == pygame.KEYDOWN:
                        if event.key == pygame.K_ESCAPE:
                            pygame.mouse.set_visible(True)
                            pygame.event.set_grab(False)
                            running = False
                        
                        # Handle dialogue input and check for exit command
                        if self.dialogue.active:
                            result = self.dialogue.handle_input(event)
                            if isinstance(result, dict) and result.get("command") == "move_player_back":
                                # Move player away from the current NPC
                                npc_map = {
                                    "HR": self.hr_npc,
                                    "CEO": self.ceo_npc,
                                    "CTO": self.cto_npc,
                                    "CFO": self.cfo_npc
                                }
                                current_npc = npc_map.get(self.dialogue.current_npc, self.hr_npc)
                                self.move_player_away_from_npc(current_npc.pos)
                                
                    elif event.type == pygame.MOUSEMOTION:
                        x, y = event.rel
                        self.player.update_rotation(x, y)
                        
                        # Handle mouse motion for dialogue UI
                        if self.dialogue.active:
                            self.dialogue.handle_mouse_motion(event.pos)
                            
                    elif event.type == pygame.MOUSEBUTTONDOWN:
                        # Handle mouse clicks for dialogue UI
                        if self.dialogue.active:
                            if self.dialogue.handle_mouse_click(event.pos):
                                continue  # Don't process other interactions if voice button was clicked

                # Handle keyboard input for movement (keep this blocked during dialogue)
                if not self.dialogue.active:
                    keys = pygame.key.get_pressed()
                    if keys[pygame.K_w]: self.player.move(0, -1)
                    if keys[pygame.K_s]: self.player.move(0, 1)
                    if keys[pygame.K_a]: self.player.move(-1, 0)
                    if keys[pygame.K_d]: self.player.move(1, 0)

                # Check NPC interactions
                current_time = time.time()
                if current_time - self.last_interaction_time > 0.5:  # Cooldown on interactions
                    # Check distance to all NPCs
                    npcs = [
                        (self.hr_npc, "HR"),
                        (self.ceo_npc, "CEO"),
                        (self.cto_npc, "CTO"),
                        (self.cfo_npc, "CFO")
                    ]
                    
                    for npc, role in npcs:
                        dx = self.player.pos[0] - npc.pos[0]
                        dz = self.player.pos[2] - npc.pos[2]
                        distance = math.sqrt(dx*dx + dz*dz)
                        
                        if distance < self.interaction_distance and not self.dialogue.active:
                            self.dialogue.start_conversation(role, self.player.pos)
                            self.last_interaction_time = current_time
                            break

                # Clear the screen and depth buffer
                glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT)

                # Save the current matrix
                glPushMatrix()

                # Apply player rotation and position
                glRotatef(self.player.rot[0], 1, 0, 0)
                glRotatef(self.player.rot[1], 0, 1, 0)
                glTranslatef(-self.player.pos[0], -self.player.pos[1], -self.player.pos[2])

                # Draw the world and NPCs
                self.world.draw()
                self.hr_npc.draw()
                self.ceo_npc.draw()
                self.cto_npc.draw()
                self.cfo_npc.draw()

                # Restore the matrix
                glPopMatrix()

                # Render dialogue system (if active)
                self.dialogue.render()

                # Swap the buffers
                pygame.display.flip()

                # Maintain 60 FPS
                pygame.time.Clock().tick(60)

        pygame.quit()

# Create and run game
game = Game3D()
game.run()

