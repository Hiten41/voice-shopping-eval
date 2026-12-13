# Voice shopping transcription evaluation

How often does Whisper preserve what a shopper asks for? This CPU benchmark checks the requested product, budget ceiling, and size in transcripts of 16 English shopping queries with rupee amounts.

## Reproduce the run

On Windows, use Windows PowerShell with the Hazel Desktop and Zira Desktop speech voices installed. The script renders each query once per voice. The evaluator pairs each clean clip with a version mixed with seeded Gaussian noise at 5 dB SNR, computed over the full clip.

```powershell
powershell -ExecutionPolicy Bypass -File ./generate_audio.ps1
python -m venv .venv
.venv/Scripts/python -m pip install -r requirements.txt
.venv/Scripts/python evaluate.py --out rerun.csv
```

The first run downloads the faster-whisper `tiny.en` model. The recorded run used Hugging Face snapshot `0d3d19a32d3338f10357c0889762bd8d64bbdeba`, CPU INT8 inference, and greedy decoding. Pass `--model` a local snapshot directory to reuse those weights. To use a different recording setup, pass `--audio` a directory of speaker folders containing every query ID as a 16 kHz mono PCM16 WAV file. The [example clips](examples/) use synthetic speech.

## Scoring

A normalized transcript earns product credit for the expected phrase, budget credit for the expected amount following an upper-bound phrase, and size credit for the expected spoken or abbreviated size after “size.” The all-constraints metric requires every applicable check to pass. Each CSV row includes the transcript and individual checks for audit.

The phrase matcher can miss equivalent wording and does not score currency identity or detect contradictions. The 32 source clips cover two synthetic speakers and one scripted corpus. The noise test measures sensitivity to one controlled perturbation. Real shopping audio would require human recordings with more variation in speech and background conditions.

## Results

| Condition | Product | Budget ceiling | Size when requested | All constraints |
| --- | ---: | ---: | ---: | ---: |
| Clean | 30/32 | 32/32 | 14/16 | 29/32 (91%) |
| 5 dB Gaussian noise | 17/32 | 21/32 | 10/16 | 13/32 (41%) |

The [64 paired-condition results](results.csv) include these cases.

| Clip | Expected | Observed |
| --- | --- | --- |
| Hazel q11, noisy | Wireless mouse under ₹900 | The product survived and the amount became 952. |
| Hazel q05, noisy | Hiking boots under ₹4,000, size nine | The amount and size survived and the product became “this.” |
| Zira q10, clean | Rain jacket under ₹1,800, size small | Whisper wrote “Rainjacket.” The phrase matcher counted the joined spelling as a product miss. |

Some budget values pass despite a currency error because the metric checks the ceiling and amount. For example, Hazel q05 rendered “rupees” as “degrees.” Scoring currency explicitly and checking the model on human speech are next steps before applying these results to a shopping product.
