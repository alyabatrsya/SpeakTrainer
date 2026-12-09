# SpeakTrainer — English Pronunciation Error Detection

A local dashboard for scoring English pronunciation word by word. Whisper turns
speech into text with word timings, Wav2Vec2 produces phoneme probabilities, and
GOP compares your pronunciation of each phoneme against its closest competitor.

## What is here

```
app.py                  Dash entry point, routing and callbacks
backend/
  config.py             paths, model registry, ARPAbet → IPA map
  audio.py              WAV/FLAC decoding, 16 kHz resampling
  asr.py                Whisper transcription with word timestamps
  g2p.py                CMUdict grapheme-to-phoneme
  ctc.py                CTC Viterbi forced alignment
  gop.py                phoneme / word GOP scoring
  models.py             lazy Wav2Vec2 loader
  dataset.py            SpeechOcean762 parquet reader
  evaluation.py         threshold sweep, metrics, model comparison
  tuning.py             hyperparameter grid for GOP aggregation
  history.py            SQLite session log
  tts.py                cached gTTS pronunciation clips
ui/
  theme.py              sidebar shell + CSS
  pages/                practice, comparison, dataset, sessions, settings, about
eval/run_evaluation.py  CLI: python -m eval.run_evaluation
eval/run_tuning.py      CLI: python -m eval.run_tuning
eval/run_asr.py         CLI: python -m eval.run_asr  (whisper-only rerun)
tests/                  alignment and metric unit tests
data/results/           model_comparison.json and eval_status.json
```

## Setup

Python 3.11 is required (PyTorch and Whisper wheels).

```
py -3.11 -m venv .venv
.venv\Scripts\activate
pip install torch torchaudio --index-url https://download.pytorch.org/whl/cpu
pip install -r requirements.txt
```

## Run

```
.venv\Scripts\python.exe app.py
```

Open http://127.0.0.1:8051.

## Score an utterance

1. Record with the mic or drop a WAV/FLAC file.
2. Check the editable transcript Whisper produced.
3. Confirm and score. Words under the GOP threshold are flagged; tap a word to
   see its phoneme scores and hear a synthesised target pronunciation.

## Evaluation

```
.venv\Scripts\python.exe -m eval.run_evaluation --val 100 --test 100 --asr 10
```

Writes `data/results/model_comparison.json`, which the Model Comparison page
renders. Utterances are sampled from SpeechOcean762, half of them containing at
least one annotated error so the error class is measurable. The validation split
(`train`) chooses the threshold; the `test` split is scored once at that threshold.

## Hyperparameter tuning

The scorer has three hyperparameters: word-level aggregation (mean, median, min),
phone-level aggregation (mean, median) and edge-frame trimming (on/off). Twelve
configurations are scored on 100 training utterances and the GOP threshold is
swept for each. The best F1 is written to `data/results/tuning.json` and applied
everywhere by `backend.config.scoring_config()`.

## Reproduction

```
.venv\Scripts\python.exe -m eval.run_tuning --n 100
.venv\Scripts\python.exe -m eval.run_evaluation --val 80 --test 80 --asr 0
.venv\Scripts\python.exe -m eval.run_asr --n 5
```

## Notes and limits

- Five acoustic models are compared: Wav2Vec2-Large TIMIT (phoneme), XLS-R 300M
  TIMIT (phoneme), Wav2Vec2-Base/Large 960h (char) and HuBERT-Base (char).
- Six Whisper sizes are compared for transcription: tiny, base, small, medium,
  large-v3 and turbo.
- Diphthongs are approximated by two IPA tokens (`AW` → a + ʊ, `AY` → a + ɪ,
  `ER` → ə + r). This is an approximation, not verified phonetic equivalence.
- The dataset is heavily imbalanced (about 2% error words), so precision on the
  error class is the honest weak point; the comparison page reports it as-is.
- Unknown words (not in CMUdict) are guessed from spelling for the character
  model and skipped for the phoneme model.