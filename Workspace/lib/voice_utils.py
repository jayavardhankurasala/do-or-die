"""Shared Edge TTS synthesis and SentenceBoundary-proportional word timing helpers.

Delegates to Workspace/lib/tts.py (WP14) while preserving WP8/WP9 function signatures.
"""

from lib.tts import (
    DEFAULT_TTS_PROFILES,
    get_tts_profile,
    proportional_words_from_sentences,
    synth_with_boundary,
    tighten_indic_clauses,
    trim_inter_sentence_dead_air,
)

__all__ = [
    "DEFAULT_TTS_PROFILES",
    "get_tts_profile",
    "proportional_words_from_sentences",
    "synth_with_boundary",
    "tighten_indic_clauses",
    "trim_inter_sentence_dead_air",
]
