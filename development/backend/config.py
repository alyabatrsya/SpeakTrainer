"""Central configuration for SpeakTrainer."""
from pathlib import Path
import json
import os

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
RESULTS_DIR = DATA_DIR / "results"
UPLOAD_DIR = DATA_DIR / "uploads"
TTS_DIR = DATA_DIR / "tts"
LOG_DIR = DATA_DIR / "logs"
DB_PATH = DATA_DIR / "history.sqlite3"

for _d in (DATA_DIR, RESULTS_DIR, UPLOAD_DIR, TTS_DIR, LOG_DIR):
    _d.mkdir(parents=True, exist_ok=True)

PROJECT_ROOT = ROOT.parent
DATASET_DIR = PROJECT_ROOT / "DATASETS"

SAMPLE_RATE = 16_000

# Candidate acoustic models compared in the evaluation page.
MODELS = {
    "phoneme_timit": {
        "label": "Wav2Vec2-Large TIMIT (phoneme)",
        "short": "W2V2-Large TIMIT",
        "family": "Wav2Vec2",
        "hf_id": "speech31/wav2vec2-large-english-TIMIT-phoneme_v3",
        "kind": "phoneme",
        "note": "Large Wav2Vec2 CTC fine-tuned on TIMIT phonemes. 44 IPA output classes.",
    },
    "phoneme_xlsr": {
        "label": "XLS-R 300M TIMIT (phoneme)",
        "short": "XLS-R 300M TIMIT",
        "family": "Wav2Vec2-XLS-R",
        "hf_id": "vitouphy/wav2vec2-xls-r-300m-timit-phoneme",
        "kind": "phoneme",
        "note": "Multilingual XLS-R 300M fine-tuned on TIMIT. One IPA token per phoneme, including diphthongs.",
    },
    "char_base": {
        "label": "Wav2Vec2-Base 960h (char)",
        "short": "W2V2-Base",
        "family": "Wav2Vec2",
        "hf_id": "facebook/wav2vec2-base-960h",
        "kind": "char",
        "note": "Base Wav2Vec2 CTC on LibriSpeech, character output. Lightest baseline.",
    },
    "char_large": {
        "label": "Wav2Vec2-Large 960h (char)",
        "short": "W2V2-Large",
        "family": "Wav2Vec2",
        "hf_id": "facebook/wav2vec2-large-960h-lv60-self",
        "kind": "char",
        "note": "Large Wav2Vec2 CTC on LibriSpeech 960h, character output.",
    },
    "char_xlsr": {
        "label": "XLS-R 300M English (char)",
        "short": "XLS-R English",
        "family": "Wav2Vec2-XLS-R",
        "hf_id": "jonatasgrosman/wav2vec2-large-xlsr-53-english",
        "kind": "char",
        "note": "XLS-R 300M CTC fine-tuned on English speech, character output.",
    },
}
DEFAULT_MODEL = "phoneme_timit"

# Default decision threshold on word-level GOP (log-probability ratio).
DEFAULT_THRESHOLD = 3.0

ASR_MODELS = {
    "tiny": {"label": "Whisper tiny", "params": "39M"},
    "base": {"label": "Whisper base", "params": "74M"},
    "small": {"label": "Whisper small", "params": "244M"},
    "medium": {"label": "Whisper medium", "params": "769M"},
    "large": {"label": "Whisper large-v3", "params": "1550M"},
    "turbo": {"label": "Whisper turbo", "params": "809M"},
}

# Competitor tokens ignored when computing GOP.
EXCLUDED_TOKENS = {"|", "[UNK]", "[PAD]", "[pad]", "<pad>", " ", ""}

# Candidate token sequences per ARPAbet phone, in order of preference. The first
# sequence whose tokens all exist in a model's vocabulary is used, so the same
# phone map can drive models with different IPA inventories (one token for /aʊ/
# vs two tokens /a/ + /ʊ/).
ARPABET_CANDIDATES = {
    "AA": [["ɑ"]], "AE": [["æ"]], "AH": [["ə"], ["ʌ"]], "AO": [["ɔ"]],
    "AW": [["aʊ"], ["a", "ʊ"]], "AY": [["aɪ"], ["a", "ɪ"]],
    "B": [["b"]], "CH": [["ʧ"], ["t", "ʃ"]], "D": [["d"]], "DH": [["ð"]],
    "EH": [["ɛ"]], "ER": [["ɝ"], ["ə", "r"], ["ə", "ɹ"]], "EY": [["eɪ"], ["e", "ɪ"]],
    "F": [["f"]], "G": [["g"]], "HH": [["h"]], "IH": [["ɪ"]], "IY": [["i"]],
    "JH": [["ʤ"], ["d", "ʒ"]], "K": [["k"]], "L": [["l"]], "M": [["m"]],
    "N": [["n"]], "NG": [["ŋ"]], "OW": [["oʊ"], ["o", "ʊ"]], "OY": [["ɔɪ"], ["ɔ", "ɪ"]],
    "P": [["p"]], "R": [["ɹ"], ["r"]], "S": [["s"]], "SH": [["ʃ"]], "T": [["t"]],
    "TH": [["θ"]], "UH": [["ʊ"]], "UW": [["u"]], "V": [["v"]], "W": [["w"]],
    "Y": [["j"], ["y"]], "Z": [["z"]], "ZH": [["ʒ"]],
}

TUNING_PATH = RESULTS_DIR / "tuning.json"
DEFAULT_SCORING_CONFIG = {"word_agg": "mean", "phone_agg": "mean", "trim": 0}


def scoring_config() -> dict:
    """Best hyperparameters from the tuning run, or the defaults."""
    try:
        data = json.loads(TUNING_PATH.read_text(encoding="utf-8"))
        cfg = data.get("best", {})
        return {
            "word_agg": cfg.get("word_agg", "mean"),
            "phone_agg": cfg.get("phone_agg", "mean"),
            "trim": int(cfg.get("trim", 0)),
        }
    except Exception:
        return dict(DEFAULT_SCORING_CONFIG)


def strip_stress(phone: str) -> str:
    return phone.rstrip("012")