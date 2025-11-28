"""
persona_manager.py
Controls:
- persona (normal, humor, custom_hidden)
- humor level (0–10)
- voice style (manly, super_manly, cute_girl, angry_old_man, robot, whisper)
- mp3 playback events
- message formatting
Fully Windows-safe (no sound hardware needed).
"""

import os
import random
import json

AUDIO_DIR = os.path.join(os.getcwd(), "audio", "memes")

class PersonaManager:
    def __init__(self):
        self.persona = "normal"
        self.humor = 0  # 0–10
        self.voice = "manly"  
        self.last_reply = ""

    # -----------------------------------------------------------
    # SETTERS
    # -----------------------------------------------------------
    def set_persona(self, name):
        self.persona = name

    def set_humor(self, level):
        self.humor = max(0, min(10, int(level)))

    def set_voice(self, style):
        self.voice = style

    # -----------------------------------------------------------
    # MESSAGE FORMATTING 
    # -----------------------------------------------------------
    def format_reply(self, user_text):
        """Returns AI-style reply based on persona, humor, and voice."""
        base = ""

        # 1) persona core
        if self.persona == "normal":
            base = f"{user_text}? Understood. Working on it."
        elif self.persona == "humor":
            jokes = [
                f"{user_text}? Bro, you sure? 😂",
                f"Ok ok chill… {user_text} incoming.",
                f"Oh damn, {user_text}? Let's do it 😎",
            ]
            base = random.choice(jokes)
        elif self.persona == "custom_hidden":
            # 18+ jokes / meme lines handled later manually
            custom = [
                f"{user_text}? Ayyy wild request ⚠️",
                f"Bruh… {user_text}… okay but don't blame me later 🤨",
            ]
            base = random.choice(custom)

        # 2) humor injection
        if self.humor > 5:
            base += random.choice([
                " 😂", " 🤣", " 😭", " 🔥",
                " (I swear I'm not drunk)", 
            ])
        elif 1 <= self.humor <= 5:
            base += random.choice([" 😅", " 😎", " 👀"])

        # 3) voice effect simulation
        voice_prefix = {
            "manly": "",
            "super_manly": "[SUPER-DEEP VOICE] ",
            "cute_girl": "[cute voice] ",
            "angry_old_man": "[grumpy] ",
            "robot": "[robotic] ",
            "whisper": "[whispers] ",
        }.get(self.voice, "")

        final = voice_prefix + base
        self.last_reply = final
        return final

    # -----------------------------------------------------------
    # AUDIO / MEME PLAYBACK (WINDOWS SAFE)
    # -----------------------------------------------------------
    def play_mp3(self, file):
        """No audio playback on Windows; just returns event."""
        path = os.path.join(AUDIO_DIR, file)
        if not os.path.exists(path):
            return {"ok": False, "msg": "mp3 not found", "file": file}

        # On Windows we only log event; Pi version will actually play sound
        return {"ok": True, "msg": "playback_event_created", "file": file}

# Global instance
persona = PersonaManager()

if __name__ == "__main__":
    print(persona.format_reply("move forward"))
    print(persona.format_reply("scan the fire"))
    print(persona.play_mp3("test.mp3"))
