"""
FORGE-0 :: ModelRegistry
Registre de tous les modèles Groq disponibles avec leurs capacités.
Se synchronise avec l'API Groq pour découvrir de nouveaux modèles.

Types de modèles :
  text    → chat completions classiques
  vision  → chat completions avec image en entrée (base64 / URL)
  audio   → transcription audio (Whisper API)
  tts     → synthèse vocale (Audio API)
  thinking → chain-of-thought natif (reasoning_format)
"""

from __future__ import annotations

import json
from pathlib import Path

DATA_DIR = Path(__file__).parent.parent / "data"
REGISTRY_PATH = DATA_DIR / "model_registry.json"

# Registre statique avec capacités déclarées
# Mis à jour manuellement au fil des releases Groq
BUILTIN_MODELS: dict[str, dict] = {
    # ── Texte / Raisonnement ─────────────────────────────────────────
    "llama-3.3-70b-versatile": {
        "type": "text",
        "capabilities": ["reasoning", "general", "analysis", "writing", "multilingual"],
        "context_window": 128_000,
        "speed": "medium",
        "use_cases": ["analyse", "rédaction", "conseil", "résumé", "classification"],
    },
    "llama-3.1-8b-instant": {
        "type": "text",
        "capabilities": ["fast", "simple", "classification", "extraction"],
        "context_window": 128_000,
        "speed": "very_fast",
        "use_cases": ["tâches simples", "extraction rapide", "reformulation"],
    },
    "moonshotai/kimi-k2-instruct": {
        "type": "text",
        "capabilities": ["coding", "technical", "structured", "debug"],
        "context_window": 128_000,
        "speed": "medium",
        "use_cases": ["génération de code", "debug", "architecture logicielle"],
    },
    # ── Raisonnement profond ─────────────────────────────────────────
    "qwen-qwq-32b": {
        "type": "thinking",
        "capabilities": ["thinking", "reasoning", "math", "logic", "complex"],
        "context_window": 128_000,
        "speed": "slow",
        "thinking": True,
        "reasoning_format": "hidden",
        "use_cases": ["problèmes complexes", "audit", "math", "logique", "stratégie"],
    },
    "deepseek-r1-distill-qwen-32b": {
        "type": "thinking",
        "capabilities": ["thinking", "reasoning", "math", "science"],
        "context_window": 128_000,
        "speed": "slow",
        "thinking": True,
        "reasoning_format": "hidden",
        "use_cases": ["recherche", "sciences", "raisonnement formel"],
    },
    # ── Vision / OCR ─────────────────────────────────────────────────
    "meta-llama/llama-4-scout-17b-16e-instruct": {
        "type": "vision",
        "capabilities": ["image", "ocr", "visual", "multimodal", "diagram"],
        "context_window": 128_000,
        "speed": "medium",
        "use_cases": ["OCR", "lecture d'image", "diagrammes", "screenshots", "documents scannés"],
        "api_pattern": "vision_chat",
    },
    "meta-llama/llama-4-maverick-17b-128e-instruct": {
        "type": "vision",
        "capabilities": ["image", "ocr", "visual", "multimodal", "complex_image"],
        "context_window": 128_000,
        "speed": "medium",
        "use_cases": ["OCR complexe", "analyse visuelle avancée", "charts", "infographies"],
        "api_pattern": "vision_chat",
    },
    "llama-3.2-11b-vision-preview": {
        "type": "vision",
        "capabilities": ["image", "ocr", "visual"],
        "context_window": 128_000,
        "speed": "fast",
        "use_cases": ["OCR rapide", "description d'image", "lecture visuelle"],
        "api_pattern": "vision_chat",
    },
    "llama-3.2-90b-vision-preview": {
        "type": "vision",
        "capabilities": ["image", "ocr", "visual", "complex_image", "detailed"],
        "context_window": 128_000,
        "speed": "slow",
        "use_cases": ["OCR haute précision", "analyse visuelle détaillée"],
        "api_pattern": "vision_chat",
    },
    # ── Audio / Transcription (Whisper) ──────────────────────────────
    "whisper-large-v3": {
        "type": "audio",
        "capabilities": ["transcription", "speech", "voice", "audio", "multilingual", "accents"],
        "speed": "medium",
        "use_cases": ["transcription audio", "sous-titres", "voix", "podcast", "réunion"],
        "api_pattern": "audio_transcription",
        "supported_formats": ["mp3", "mp4", "wav", "m4a", "ogg", "flac", "webm"],
    },
    "whisper-large-v3-turbo": {
        "type": "audio",
        "capabilities": ["transcription", "speech", "voice", "audio", "fast"],
        "speed": "fast",
        "use_cases": ["transcription rapide", "temps réel", "voix"],
        "api_pattern": "audio_transcription",
        "supported_formats": ["mp3", "mp4", "wav", "m4a", "ogg", "flac", "webm"],
    },
    "distil-whisper-large-v3-en": {
        "type": "audio",
        "capabilities": ["transcription", "english", "speech", "voice", "very_fast"],
        "speed": "very_fast",
        "use_cases": ["transcription anglais", "temps réel anglais"],
        "api_pattern": "audio_transcription",
        "supported_formats": ["mp3", "mp4", "wav", "m4a"],
    },
    # ── Synthèse vocale (TTS) ────────────────────────────────────────
    "playai-tts": {
        "type": "tts",
        "capabilities": ["text_to_speech", "voice_generation", "audio_output", "multilingual_tts"],
        "speed": "fast",
        "use_cases": ["synthèse vocale", "lecture audio", "audiobook", "voix off"],
        "api_pattern": "tts",
    },
    "playai-tts-arabic": {
        "type": "tts",
        "capabilities": ["text_to_speech", "arabic", "voice_generation"],
        "speed": "fast",
        "use_cases": ["synthèse vocale arabe"],
        "api_pattern": "tts",
    },
}

# Templates d'appel API par type de modèle
# Injectés dans le code généré par AgentSmith lors d'une évolution de modèle
API_PATTERNS: dict[str, str] = {
    "vision_chat": """\
        from dotenv import load_dotenv
        import base64
        from pathlib import Path
        load_dotenv(Path(__file__).parent.parent / ".env")
        from groq import Groq
        client = Groq()

        # Détecter si la tâche contient un chemin d'image
        import re
        image_path_match = re.search(r'[\\/]?\\S+\\.(?:png|jpg|jpeg|gif|webp|bmp)', task, re.IGNORECASE)
        image_content = []
        if image_path_match:
            img_path = Path(image_path_match.group(0))
            if img_path.exists():
                img_b64 = base64.b64encode(img_path.read_bytes()).decode()
                ext = img_path.suffix.lstrip('.').lower()
                mime = f"image/{ext}" if ext != 'jpg' else "image/jpeg"
                image_content.append({
                    "type": "image_url",
                    "image_url": {"url": f"data:{mime};base64,{img_b64}"}
                })
        image_content.append({"type": "text", "text": task})

        messages = []
        if context:
            messages.append({"role": "user", "content": f"Contexte: {context}"})
        messages.append({"role": "user", "content": image_content})

        response = client.chat.completions.create(
            model=self.MODEL,
            messages=[{"role": "system", "content": self.SYSTEM}] + messages,
            max_tokens=4096,
        )
        return response.choices[0].message.content.strip()""",

    "audio_transcription": """\
        from dotenv import load_dotenv
        from pathlib import Path
        load_dotenv(Path(__file__).parent.parent / ".env")
        from groq import Groq
        client = Groq()

        # Extraire le chemin audio de la tâche
        import re
        audio_match = re.search(
            r'["\']?([\\w./\\\\: -]+\\.(?:mp3|mp4|wav|m4a|ogg|flac|webm))["\']?',
            task, re.IGNORECASE
        )
        if audio_match:
            audio_path = Path(audio_match.group(1).strip())
            if audio_path.exists():
                with open(audio_path, "rb") as f:
                    transcription = client.audio.transcriptions.create(
                        file=(audio_path.name, f),
                        model=self.MODEL,
                        response_format="text",
                    )
                return str(transcription)

        # Fallback : retourner une explication si pas de fichier audio
        return "Aucun fichier audio valide trouvé dans la tâche." \
""",

    "tts": """\
        from dotenv import load_dotenv
        from pathlib import Path
        import re
        load_dotenv(Path(__file__).parent.parent / ".env")
        from groq import Groq
        client = Groq()

        # Extraire le texte à synthétiser (retirer les chemins de fichiers)
        text_to_speak = re.sub(r'@?[\\/]?\\S+\\.\\w+', '', task).strip() or task
        output_path = Path("/tmp/forge_tts_output.wav")

        response = client.audio.speech.create(
            model=self.MODEL,
            voice="Fritz-PlayAI",   # voix par défaut
            input=text_to_speak,
            response_format="wav",
        )
        output_path.write_bytes(response.content)
        return str(output_path) \
""",
}


class ModelRegistry:
    """Registre des modèles Groq avec recommandation par capacité."""

    def __init__(self) -> None:
        self.models = self._load()

    def _load(self) -> dict[str, dict]:
        """Charge le registre (fichier local si existe, sinon builtin)."""
        if REGISTRY_PATH.exists():
            try:
                with open(REGISTRY_PATH) as f:
                    saved = json.load(f)
                # Fusionner avec les builtins (les nouveaux modèles locaux écrasent)
                merged = {**BUILTIN_MODELS, **saved}
                return merged
            except Exception:
                pass
        return dict(BUILTIN_MODELS)

    def sync_from_groq(self) -> list[str]:
        """
        Interroge l'API Groq pour lister les modèles disponibles.
        Ajoute au registre les modèles inconnus avec des métadonnées minimales.
        Retourne la liste des nouveaux modèles découverts.
        """
        try:
            from dotenv import load_dotenv
            load_dotenv(Path(__file__).parent.parent / ".env")
            from groq import Groq
            client = Groq()
            groq_models = client.models.list()
        except Exception as e:
            print(f"  [ModelRegistry] Sync Groq échouée : {e}")
            return []

        new_models = []
        for m in groq_models.data:
            mid = m.id
            if mid not in self.models:
                # Inférer le type depuis l'identifiant
                mtype = "audio" if "whisper" in mid else \
                        "tts" if "tts" in mid or "playai" in mid else \
                        "vision" if "vision" in mid or "llama-4" in mid else "text"
                self.models[mid] = {
                    "type": mtype,
                    "capabilities": [mtype, "unknown"],
                    "speed": "unknown",
                    "use_cases": [],
                    "discovered": True,
                }
                new_models.append(mid)

        if new_models:
            self._save()
            print(f"  [ModelRegistry] {len(new_models)} nouveau(x) modèle(s) découvert(s) : {new_models}")
        return new_models

    def _save(self) -> None:
        """Sauvegarde le registre étendu localement."""
        with open(REGISTRY_PATH, "w") as f:
            json.dump(self.models, f, indent=2, ensure_ascii=False)

    def recommend(self, task_description: str, current_model: str | None = None) -> dict | None:
        """
        Recommande le modèle le plus adapté à une description de tâche.
        Retourne None si le modèle actuel est déjà optimal.
        """
        task_lower = task_description.lower()

        # Mots-clés → capacités requises
        KEYWORDS: list[tuple[list[str], str]] = [
            (["ocr", "image", "photo", "screenshot", "scan", "visuel", "png", "jpg", "jpeg", "lire une image"], "ocr"),
            (["audio", "voix", "transcrire", "transcription", "mp3", "wav", "podcast", "réunion", "parole"], "transcription"),
            (["synthèse vocale", "text to speech", "tts", "lire à voix haute", "générer audio"], "text_to_speech"),
            (["raisonnement", "complexe", "audit", "stratégie", "mathématiques", "logique", "réfléchir"], "thinking"),
            (["code", "python", "javascript", "debug", "programmer", "développer", "script"], "coding"),
            (["rapide", "simple", "extraction", "classifier", "vite"], "fast"),
        ]

        needed_capability = None
        for keywords, capability in KEYWORDS:
            if any(kw in task_lower for kw in keywords):
                needed_capability = capability
                break

        if needed_capability is None:
            return None

        # Trouver le meilleur modèle avec cette capacité
        candidates = [
            (mid, info) for mid, info in self.models.items()
            if needed_capability in info.get("capabilities", [])
        ]
        if not candidates:
            return None

        # Préférer les modèles non-preview, non-discovered, vitesse medium
        def score(item):
            mid, info = item
            s = 0
            if "preview" not in mid:
                s += 2
            if not info.get("discovered"):
                s += 2
            speed_scores = {"very_fast": 1, "fast": 2, "medium": 3, "slow": 1}
            s += speed_scores.get(info.get("speed", "medium"), 0)
            return s

        best_id, best_info = max(candidates, key=score)

        if best_id == current_model:
            return None  # déjà optimal

        return {"model_id": best_id, **best_info}

    def get_api_pattern(self, model_id: str) -> str | None:
        """Retourne le template de code d'appel API pour ce modèle."""
        info = self.models.get(model_id, {})
        pattern_key = info.get("api_pattern")
        return API_PATTERNS.get(pattern_key) if pattern_key else None

    def get(self, model_id: str) -> dict | None:
        return self.models.get(model_id)

    def list_by_type(self, model_type: str) -> list[dict]:
        return [
            {"id": mid, **info}
            for mid, info in self.models.items()
            if info.get("type") == model_type
        ]
