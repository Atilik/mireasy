import hashlib
import os

import numpy as np
import librosa
from demucs.pretrained import get_model
from demucs.apply import apply_model
import torch

from .core import AUDIO_EXTS
from .paths import models_dir

# torch runs multi-threaded (its default). An old single-thread pin here
# ("prevents segfaults in loops") was re-tested on the current stack
# (torch 2.8, py3.11): looped separations are stable, ~1.4x faster for
# Demucs and ~2.9x for BEAT THIS!, and the extracted descriptors (onsets,
# syncopation) are unchanged. Set torch.set_num_threads() yourself if you
# need to limit CPU usage.



# Global cache for the model
_MODEL = None       # the PyTorch model
_SESSION = None     # the ONNX Runtime session

# Settings that are also written to the exported CSV (mireasy/export.py).
MODEL_NAME = "htdemucs"
SHIFTS = 0          # no random time shift: the same file gives the same stem
OVERLAP = 0.25

# What runs the model: "onnx" (ONNX Runtime, the default) or "torch" (PyTorch).
# Both run the same htdemucs weights and give the same stems (the samples
# differ by about 0.0001).
ENGINE = "onnx"

# htdemucs as one ONNX file: an export of the original weights (MIT). The
# address names one fixed state of that file, and its SHA-256 is checked
# after the download.
ONNX_FILE = "htdemucs.onnx"
ONNX_URL = ("https://huggingface.co/StemSplitio/htdemucs-onnx/resolve/"
            "d54ed9eb60e258ea82131c6ee14578628816456a/htdemucs.onnx")
ONNX_SHA256 = "68d0bf16428ef66e692cdff8a9ccf28f1ef3f69440d57e58605a4cc55fcc5e74"
SAMPLERATE = 44100
SOURCES = ["drums", "bass", "other", "vocals"]      # the order of the model's outputs


def _load_model():
    """Load the htdemucs model, from disk without the internet when possible.

    Demucs 4.1 keeps its models on the Hugging Face hub and asks the hub about
    the file on every load, also when the file is already on disk. So the copy
    on disk is tried first, and only when there is none yet (the first use)
    does Demucs download as usual. Demucs 4.0 keeps one file in the torch
    cache and never asks again, so it needs nothing special.
    """
    try:
        import huggingface_hub
        from demucs.hf import get_hf_model
    except ImportError:
        return get_model(name=MODEL_NAME)

    download = huggingface_hub.hf_hub_download

    def from_disk_only(*args, **kwargs):
        return download(*args, **{**kwargs, "local_files_only": True})

    # Demucs looks this function up when it loads, so it gets the disk-only one.
    huggingface_hub.hf_hub_download = from_disk_only
    try:
        return get_hf_model(MODEL_NAME)
    except Exception:
        pass        # not on disk yet
    finally:
        huggingface_hub.hf_hub_download = download
    return get_model(name=MODEL_NAME)


def _sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def _onnx_model_path():
    """The htdemucs ONNX file in the models folder. It is downloaded once
    (316 MB) and only kept when it is exactly the expected file."""
    path = os.path.join(models_dir(), ONNX_FILE)
    if os.path.isfile(path):
        return path
    from .download_models import download
    os.makedirs(models_dir(), exist_ok=True)
    print(f"Downloading the Demucs model (316 MB, only once) → {path}")
    fresh = path + ".download"
    download(ONNX_URL, fresh)
    if _sha256(fresh) != ONNX_SHA256:
        os.remove(fresh)
        raise RuntimeError(
            "The downloaded Demucs model is not the expected file, so it was not kept. "
            "Please try again. If it happens again, open an issue at "
            "https://github.com/Atilik/mireasy/issues")
    os.replace(fresh, path)
    return path


def _onnx_session():
    """The ONNX Runtime session for htdemucs (loaded once, on the CPU)."""
    global _SESSION
    if _SESSION is None:
        import onnxruntime
        _SESSION = onnxruntime.InferenceSession(_onnx_model_path(),
                                                providers=["CPUExecutionProvider"])
    return _SESSION


def _apply_onnx(session, mix, progress=True):
    """
    Separate a waveform (channels, samples) into (sources, channels, samples).

    The ONNX model takes pieces of a fixed length (7.8 s). The song is cut and
    joined again exactly as Demucs does it in ``apply_model`` with
    ``split=True``, ``overlap=OVERLAP`` and no shifts: pieces that overlap by a
    quarter, a short last piece filled up with the audio around it, and a
    triangle-shaped weight for the join. That is why the stems are the same as
    from PyTorch.
    """
    entry = session.get_inputs()[0]
    segment = entry.shape[-1]
    length = mix.shape[-1]
    stride = int((1 - OVERLAP) * segment)
    weight = np.concatenate([np.arange(1, segment // 2 + 1),
                             np.arange(segment - segment // 2, 0, -1)]).astype(np.float32)
    weight /= weight.max()
    out = np.zeros((len(SOURCES), mix.shape[0], length), dtype=np.float32)
    sum_weight = np.zeros(length, dtype=np.float32)
    offsets = range(0, length, stride)
    if progress:
        import tqdm
        offsets = tqdm.tqdm(offsets, unit_scale=float(format(stride / SAMPLERATE, ".2f")),
                            ncols=120, unit="seconds")
    for offset in offsets:
        piece = min(length - offset, segment)
        missing = segment - piece
        start = offset - missing // 2
        end = start + segment
        first, last = max(0, start), min(length, end)
        padded = np.pad(mix[:, first:last], ((0, 0), (first - start, end - last)))
        estimate = session.run(None, {entry.name: padded[np.newaxis]})[0][0]
        estimate = estimate[..., missing // 2: missing // 2 + piece]
        out[..., offset:offset + piece] += weight[:piece] * estimate
        sum_weight[offset:offset + piece] += weight[:piece]
    return out / sum_weight


def _load_audio_array(file, samplerate, channels):
    """
    Load an audio file as a float32 array (channels, samples) at the model's
    sample rate. Demucs must see audio at its training rate (44.1 kHz for
    htdemucs), a 48 kHz file fed as-is degrades the separation. librosa
    also decodes .m4a (via ffmpeg), which torchaudio cannot in this env.
    """
    y, _ = librosa.load(file, sr=samplerate, mono=False)
    if y.ndim == 1:
        y = y[np.newaxis, :]
    if y.shape[0] != channels:
        # Mono -> stereo, or >2 channels -> downmix; htdemucs wants stereo
        # (mono input would crash its first conv layer)
        y = np.repeat(y.mean(axis=0, keepdims=True), channels, axis=0)
    return np.ascontiguousarray(y, dtype=np.float32)


def _load_audio(file, samplerate, channels):
    """The same audio as a tensor, for the PyTorch model."""
    return torch.from_numpy(_load_audio_array(file, samplerate, channels))


def separate(file, target_source="drums", gpu=None):
    """
    Run Demucs source separation on an audio file to isolate stems.

    Parameters
    ----------
    file :  str
            Path to the mixture audio file to separate.
            
    target_source : str
            target source to separate. (optional, default = Drums)
    
    gpu : bool, str, or torch.device
          Compute device. None/False = CPU, True = CUDA if available
          (falls back to CPU with a warning), or an explicit device
          (e.g. "cuda:0", "mps", torch.device("cuda")). Only the PyTorch
          engine uses it: the ONNX model always runs on the CPU.
          
    Returns
    -------
    target_source : np.ndarray
            Isolated target stem (e.g. drums), converted to mono.
    
    accompaniments : np.ndarray
                    Isolated and combined signal, converted to mono.
                    
    sr : int
         Sample rate of the returned signals (the model's rate, 44.1 kHz)
    """
    global _MODEL

    # Validate inputs up front, before any audio or model loading
    SOURCE = ['vocals', 'drums', 'bass', 'other']
    if target_source not in SOURCE:
        raise ValueError(f"Unknown target source '{target_source}'. Choose from: {SOURCE}")

    if not file.lower().endswith(AUDIO_EXTS):
        raise ValueError(f"Unsupported audio format: {file}. Supported: {AUDIO_EXTS}")

    if ENGINE == "onnx":
        if gpu is not None and gpu is not False:
            print("The ONNX model runs on the CPU, so the gpu setting is not used.")
        waveform = _load_audio_array(file, SAMPLERATE, 2)
        sources_dict = dict(zip(SOURCES, _apply_onnx(_onnx_session(), waveform)))
        target = sources_dict[target_source].T
        accompaniments = sum(sources_dict[s] for s in SOURCE if s != target_source).T
        return np.mean(target, axis=1), np.mean(accompaniments, axis=1), SAMPLERATE

    if _MODEL is None:
        _MODEL = _load_model()
        _MODEL.eval()

    # Resolve the compute device on every call (the cached model is moved as
    # needed, so a later gpu= argument is not silently ignored).
    if gpu is None or gpu is False:
        device = torch.device("cpu")
    elif gpu is True:
        if torch.cuda.is_available():
            device = torch.device("cuda")
        else:
            print("CUDA not available, falling back to CPU.")
            device = torch.device("cpu")
    else:
        device = torch.device(gpu)

    model = _MODEL.to(device)

    # Load at the model's own sample rate and channel count
    waveform = _load_audio(file, model.samplerate, model.audio_channels)
    sr = model.samplerate

    # Apply separation. shifts=0 is required for reproducible results:
    # Demucs's default (shifts=1) shifts the input by a random 0–0.5 s before
    # separating, so the same file gives a slightly different stem, and a
    # different syncopation score, on every run. The ~0.1 dB quality gain of
    # the shift trick is irrelevant for onset detection.
    waveform = waveform.unsqueeze(0)
    sources = apply_model(model, waveform, shifts=SHIFTS, split=True, overlap=OVERLAP,
                          progress=True, device=device)[0]

    # Map sources to names
    sources_dict = dict(zip(model.sources, sources))

    # Everything that isn't the target is accompaniment (exact match, not substring)
    accompaniment = [s for s in SOURCE if s != target_source]

    # Sum the accompaniment stems and grab the target stem
    accompaniments = sum(sources_dict[s] for s in accompaniment)
    target = sources_dict[target_source]
    
    # Convert from Tensor to Numpy
    target = target.detach().cpu().numpy().T
    accompaniments = accompaniments.detach().cpu().numpy().T
    
    # Convert to mono
    if len(target.shape) != 1:
        target = np.mean(target, axis=1)
    
    if len(accompaniments.shape) != 1:
        accompaniments = np.mean(accompaniments, axis=1)
    
    return target, accompaniments, sr
