"""수록된 헬라어 형태의 음성을 만들어 docs/audio/에 넣는다. 이미 있는 파일은 건너뛴다.

에라스무스식 목표 발음(gr_audio.ipa)을 이탈리아어 음성에 IPA로 지정해 합성하고,
만든 소리를 음소 받아쓰기 모델로 들어 목표와 비교한다. 오류율이 기준을 넘으면 말 빠르기를 바꿔
다시 만들고 가장 나은 것을 쓴다. 검사 결과는 build/grtts/check.json에 남는다.

build/asr-venv의 파이썬으로 실행한다: ../build/asr-venv/Scripts/python tts_build_gr.py [개수 제한]
"""
import base64
import io
import json
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import soundfile as sf

import gr_audio

ROOT = Path(__file__).parent.parent
OUT = ROOT / 'docs' / 'audio'
WORK = ROOT / 'build' / 'grtts'
KEY = (ROOT / '.secrets' / 'google_tts_key.txt').read_text(encoding='utf-8').strip()
URL = 'https://texttospeech.googleapis.com/v1/text:synthesize'
LIMIT = 0.25            # 이 오류율을 넘으면 다시 만든다
RATES = [1.0, 0.85, 1.15]


def synth(word, rate):
    body = json.dumps({'input': {'ssml': gr_audio.ssml(word)},
                       'voice': {'languageCode': 'it-IT', 'name': gr_audio.VOICE},
                       'audioConfig': {'audioEncoding': 'LINEAR16', 'sampleRateHertz': 16000, 'speakingRate': rate}}).encode()
    for attempt in range(6):
        req = urllib.request.Request(URL, data=body, headers={'X-Goog-Api-Key': KEY, 'Content-Type': 'application/json'})
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                data = base64.b64decode(json.load(r)['audioContent'])
            x, sr = sf.read(io.BytesIO(data), dtype='float32')
            return x
        except urllib.error.HTTPError as e:
            if e.code not in (429, 500, 503):
                raise
        except OSError:
            pass
        time.sleep(2 ** attempt)
    raise RuntimeError(f'{word} 재시도 초과')


def main():
    forms = {}
    for part in sorted((ROOT / 'build' / 'parts').glob('*.json')):
        for c in json.loads(part.read_text(encoding='utf-8'))['chapters']:
            if c['lang'] != 'gr':
                continue
            for v in c['verses']:
                for w in v['w']:
                    if 'a' in w:
                        forms.setdefault(w['a'], w['segs'][0]['x'])
    todo = [(n, w) for n, w in forms.items() if not (OUT / f'{n}.mp3').exists()]
    if len(sys.argv) > 1:
        todo = todo[:int(sys.argv[1])]
    print(f'전체 {len(forms)}개, 만들 것 {len(todo)}개', flush=True)
    if not todo:
        return
    sys.argv = sys.argv[:1]
    import gr_audio_check as chk            # 모델 적재 (torch)
    proc, model = chk.load_model()
    log_path = WORK / 'check.json'
    log = json.loads(log_path.read_text(encoding='utf-8')) if log_path.exists() else {}
    with ThreadPoolExecutor(6) as pool:
        for k in range(0, len(todo), 60):
            batch = todo[k:k + 60]
            best = {n: None for n, _ in batch}
            pending = batch
            for rate in RATES:
                audios = list(pool.map(lambda nw: synth(nw[1], rate), pending))
                nxt = []
                for (n, w), x in zip(pending, audios):
                    heard, err, per = chk.score(proc, model, x, gr_audio.tts_ipa(w))
                    if best[n] is None or per < best[n][2]:
                        best[n] = (x, heard, per, rate)
                    if per > LIMIT:
                        nxt.append((n, w))
                pending = nxt
                if not pending:
                    break
            for n, w in batch:
                x, heard, per, rate = best[n]
                sf.write(OUT / f'{n}.mp3', x, 16000, format='MP3')
                log[n] = {'word': w, 'target': gr_audio.tts_ipa(w), 'heard': heard, 'per': per, 'rate': rate}
            log_path.write_text(json.dumps(log, ensure_ascii=False, indent=0), encoding='utf-8')
            print(min(k + 60, len(todo)), '/', len(todo), flush=True)
    pers = [e['per'] for e in log.values()]
    bad = sorted((e for e in log.values() if e['per'] > LIMIT), key=lambda e: -e['per'])
    print('평균 음소 오류율', round(sum(pers) / len(pers), 3), '완전 일치', sum(p == 0 for p in pers), '/', len(pers))
    print('기준 초과', len(bad))
    for e in bad[:30]:
        print(e['word'], e['target'], '|', e['heard'], e['per'])


main()
