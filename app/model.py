"""Turns text into numbers that are close together when the meaning is close. Runs offline on the processor."""
from pathlib import Path

import numpy as np

MODEL_DIR = Path(__file__).resolve().parents[1] / "model"


class Embedder:
    def __init__(self, folder: Path = MODEL_DIR):
        if not (folder / "model.onnx").exists() or not (folder / "tokenizer.json").exists():
            raise RuntimeError("The language model is missing. Run: python get_model.py")
        import onnxruntime
        from tokenizers import Padding, Tokenizer, Truncation
        tokenizer = Tokenizer.from_file(str(folder / "tokenizer.json"))
        tokenizer.truncation = Truncation(max_length=256)
        tokenizer.padding = Padding(pad_id=0, pad_token="[PAD]")  # only as long as the longest text in the batch
        self.tokenizer = tokenizer.compile()
        options = onnxruntime.SessionOptions()
        options.intra_op_num_threads = 2
        self.session = onnxruntime.InferenceSession(str(folder / "model.onnx"), options, providers=["CPUExecutionProvider"])
        self.inputs = {i.name for i in self.session.get_inputs()}

    def __call__(self, texts: list[str]) -> np.ndarray:
        parts = []
        for start in range(0, len(texts), 16):
            batch = self.tokenizer.encode_batch(texts[start:start + 16])
            mask = np.array([b.attention_mask for b in batch], dtype=np.int64)
            feed = {"input_ids": np.array([b.ids for b in batch], dtype=np.int64), "attention_mask": mask,
                    "token_type_ids": np.zeros_like(mask)}
            hidden = self.session.run(None, {k: v for k, v in feed.items() if k in self.inputs})[0]
            weight = mask[..., None].astype(np.float32)
            parts.append((hidden * weight).sum(1) / weight.sum(1))
        vectors = np.concatenate(parts)
        return vectors / np.linalg.norm(vectors, axis=1, keepdims=True)
