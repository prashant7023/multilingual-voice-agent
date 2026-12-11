"""Our pipeline processors. Order in the pipeline:

transport in -> KeypadRouter -> STT -> InputRedaction -> user aggregator -> LLM
  -> PreSpeechChecks -> Normaliser -> TTS -> transport out -> assistant aggregator
"""
