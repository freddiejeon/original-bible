"""헬라어 음성 파일을 음소 받아쓰기 모델로 듣고 목표 발음(IPA)과 비교한다.

build/asr-venv의 파이썬으로 실행한다 (torch·transformers 필요):
  ../build/asr-venv/Scripts/python gr_audio_check.py 목록.json 결과.json
목록.json: [{"wav": 경로, "target": IPA}, ...]  wav는 16kHz 모노 LINEAR16.
모델: facebook/wav2vec2-xlsr-53-espeak-cv-ft (여러 언어 음소 인식, espeak IPA 출력).
"""
import json
import sys
import wave

import numpy as np
import torch
from transformers import AutoProcessor, Wav2Vec2ForCTC

MODEL = 'facebook/wav2vec2-xlsr-53-espeak-cv-ft'
# 인식 결과를 목표 표기 수준으로 맞춘다 (길이·강세 표시, 비슷한 모음 소리)
NORM = [('ː', ''), ('ˑ', ''), ('ˈ', ''), ('ˌ', ''), ('ʰ', ''), ('ʲ', ''), ('̃', ''), ('̪', ''), ('̩', ''),
        ('ɛ', 'e'), ('ɔ', 'o'), ('ʏ', 'y'), ('ɪ', 'i'), ('ʊ', 'u'), ('ɑ', 'a'), ('ɐ', 'a'), ('æ', 'a'),
        ('ɾ', 'r'), ('ʁ', 'r'), ('ʀ', 'r'), ('ɹ', 'r'), ('ɡ', 'g'), ('ɫ', 'l'), ('ʝ', 'j'), ('ɣ', 'g'),
        ('ts', 'ts'), ('ə', 'e')]


def norm(s):
    for a, b in NORM:
        s = s.replace(a, b)
    return ''.join(c for c in s if not c.isdigit() and c != ' ')


def edit(a, b):
    d = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        prev, d[0] = d[0], i
        for j, cb in enumerate(b, 1):
            prev, d[j] = d[j], min(d[j] + 1, d[j - 1] + 1, prev + (ca != cb))
    return d[-1]


def load(path):
    with wave.open(path) as w:
        assert w.getframerate() == 16000 and w.getnchannels() == 1
        x = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768
    return x


def load_model():
    return AutoProcessor.from_pretrained(MODEL), Wav2Vec2ForCTC.from_pretrained(MODEL).eval()


def score(proc, model, x, target):
    """소리(16kHz float 배열)를 받아 적어 (들린 음소, 편집 거리, 음소 오류율)을 돌려준다."""
    inp = proc(x, sampling_rate=16000, return_tensors='pt')
    with torch.no_grad():
        ids = model(inp.input_values).logits.argmax(-1)
    raw = proc.batch_decode(ids)[0]
    got, want = norm(raw), norm(target)
    e = edit(got, want)
    return raw, e, round(e / max(len(want), 1), 3)


def main():
    items = json.load(open(sys.argv[1], encoding='utf-8'))
    proc, model = load_model()
    for it in items:
        raw, e, per = score(proc, model, load(it['wav']), it['target'])
        it.update(heard=raw, err=e, per=per)
    json.dump(items, open(sys.argv[2], 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
    print('평균 음소 오류율', round(sum(i['per'] for i in items) / len(items), 3), '완전 일치', sum(i['err'] == 0 for i in items), '/', len(items))


if __name__ == '__main__':
    main()
