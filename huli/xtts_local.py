"""Trabalhador opcional, executado com o Python separado do XTTS."""

import sys
import wave
from pathlib import Path


def main():
    import numpy as np
    import torch
    from TTS.tts.configs.xtts_config import XttsConfig
    from TTS.tts.models.xtts import Xtts

    model_dir, sample, output = sys.argv[1:]
    torch.set_num_threads(4)
    text = sys.stdin.buffer.read().decode("utf-8")
    config = XttsConfig()
    config.load_json(str(Path(model_dir) / "config.json"))
    model = Xtts.init_from_config(config)
    model.load_checkpoint(config, checkpoint_dir=model_dir, eval=True)
    with torch.inference_mode():
        result = model.synthesize(
            text, speaker_wav=[sample], language="pt", enable_text_splitting=True
        )
    pcm = (np.clip(result["wav"], -1, 1) * 32767).astype("<i2")
    with wave.open(output, "wb") as wav:
        wav.setparams((1, 2, config.audio.output_sample_rate, 0, "NONE", ""))
        wav.writeframes(pcm.tobytes())


if __name__ == "__main__":
    main()
