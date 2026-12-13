"""본문 구간 파일에서 낱말 색인(build/conc)과 책별 한국어 본문(build/ko)을 만든다. build_app.py가 부른다.

conc/H0.json = {"H1": [[뜻, [자리, ...]], ...]}  스트롱 번호 500개씩 한 파일. 같은 번호라도 뜻이 다르면 나눈다.
자리 = 전체 장 순서(0부터) * 200 + 절. 파일에는 앞 자리와의 차이로 적는다.
conc/words.json = [[스트롱 번호, 표제어, 뜻, 나온 절 수], ...]                 원어·번호 검색용
conc/forms-H.json = {"ויברא": ["H1254"], ...}  모음과 강세를 뗀 본문 속 글자 → 스트롱 번호
ko/gen.json = [[1장 1절, 1장 2절, ...], ...]
"""
import json
import re
import shutil
import unicodedata
from pathlib import Path

BUILD = Path(__file__).parent.parent / 'build'


def dump(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')


def bare(text):
    """모음·강세·문장 부호를 떼고 소문자로 바꾼 글자. app/template.html의 bare와 같아야 한다."""
    return ''.join(c for c in unicodedata.normalize('NFD', text.lower()) if unicodedata.category(c)[0] == 'L').replace('ς', 'σ')


def build():
    index, texts, lemmas, forms, at = {}, {}, {}, {'H': {}, 'G': {}}, -1
    for part in json.loads((BUILD / 'manifest.json').read_text(encoding='utf-8')):
        data = json.loads((BUILD / 'parts' / f"{part['file']}.json").read_text(encoding='utf-8'))
        lemmas.update((sid, e['lemma']) for sid, e in data['lex'].items())
        for c in data['chapters']:
            at += 1
            assert [v['n'] for v in c['verses']] == list(range(1, len(c['verses']) + 1)) and len(c['verses']) < 200, c['id']
            texts.setdefault(part['file'].split('-')[0], []).append([v['ko'] for v in c['verses']])
            for v in c['verses']:
                for w, seg in ((w, s) for w in v['w'] for s in w['segs'] if s.get('sid')):
                    for form in sorted({bare(w['t']), bare(seg['x'])} - {bare(lemmas[seg['sid']])}):
                        sids = forms[seg['sid'][0]].setdefault(form, [])
                        if seg['sid'] not in sids:
                            sids.append(seg['sid'])
                    places = index.setdefault(seg['sid'], {}).setdefault(seg['ko'], [])
                    if not places or places[-1] != at * 200 + v['n']:
                        places.append(at * 200 + v['n'])
    shards = {}
    for sid, senses in index.items():
        shard = sid[0] + str(int(re.sub(r'\D', '', sid)) // 500)
        shards.setdefault(shard, {})[sid] = [[ko, [b - a for a, b in zip([0] + p, p)]]
                                             for ko, p in sorted(senses.items(), key=lambda x: -len(x[1]))]
    for name, files in (('conc', shards), ('ko', texts)):
        shutil.rmtree(BUILD / name, ignore_errors=True)
        (BUILD / name).mkdir()
        for f, data in files.items():
            dump(BUILD / name / f'{f}.json', data)
    words = []
    for sid, senses in index.items():
        top = sorted(senses, key=lambda ko: -len(senses[ko]))[:3]
        words.append([sid, lemmas[sid], ' / '.join(top), len(set().union(*senses.values()))])
    words.sort(key=lambda w: -w[3])
    dump(BUILD / 'conc' / 'words.json', words)
    for k in forms:
        dump(BUILD / 'conc' / f'forms-{k}.json', forms[k])


if __name__ == '__main__':
    build()
