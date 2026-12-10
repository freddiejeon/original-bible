"""헬라어 단어의 목표 발음(IPA)과 합성용 표기를 만든다.

목표 발음은 앱의 한글 표기(pron.greek → to_hangul)와 맞춘 에라스무스식이다:
θ=t, φ=f, χ=k, υ=y(위), η=e, ω=o, ευ=ju(유), ου=u, 거친 숨표=h, 악센트 있는 음절에 강세.
"""
import unicodedata as ud

import pron

ACCENTS = {'́', '̀', '͂'}   # 양음·억음·곡음 부호
V_IPA = {'a': 'a', 'e': 'e', 'ē': 'e', 'i': 'i', 'o': 'o', 'ō': 'o', 'y': 'y',
         'ai': 'ai', 'ei': 'ei', 'oi': 'oi', 'ou': 'u', 'au': 'au', 'eu': 'ju', 'ēu': 'eu', 'yi': 'y'}
C_IPA = {'b': 'b', 'g': 'g', 'd': 'd', 'z': 'z', 'th': 't', 'k': 'k', 'l': 'l', 'm': 'm', 'n': 'n',
         'p': 'p', 'r': 'r', 'rh': 'r', 's': 's', 't': 't', 'ph': 'f', 'ch': 'k', 'x': 'k', 'ps': 'p',
         'h': 'h', 'i': 'j', '': 's'}


def stress_vowel(word):
    """악센트가 놓인 모음이 몇 번째 모음 토큰인지 (없으면 None)."""
    toks = pron.greek(word)
    # 글자별 악센트를 모음 토큰에 대응: greek()와 같은 순서로 모음 글자를 센다
    chars = []
    for ch in ud.normalize('NFD', word.lower()):
        if ud.category(ch) == 'Mn':
            if chars:
                chars[-1][1].add(ch)
        elif ch in pron.G_V or ch in pron.G_C or ch in 'ξψ':
            chars.append([ch, set()])
    acc_char = next((i for i, (_, m) in enumerate(chars) if m & ACCENTS), None)
    if acc_char is None:
        return None
    # 토큰을 다시 걸으며 각 모음 토큰이 덮는 글자 범위를 찾는다
    vi, ci = -1, 0
    for t in toks:
        kind, lat = t[0], t[1]
        if kind == 'V':
            vi += 1
            width = 2 if lat in V_IPA and len(lat) == 2 and lat not in ('ē',) else 1
            if ci <= acc_char < ci + width:
                return vi
            ci += width
        else:
            # 자음 토큰: ξ·ψ는 두 토큰이 한 글자, 반모음 i·h는 글자 수에 따라
            if lat in ('x', 'ps'):
                ci += 1
            elif lat == '' :
                pass
            elif lat == 'h':
                pass                      # 숨표는 글자가 아님
            else:
                ci += 1
    return None


def ipa(word):
    """목표 발음 IPA 문자열 (강세 표시 ˈ는 음절 앞에)."""
    toks = pron.greek(word)
    sv = stress_vowel(word)
    out, vi = [], -1
    for t in toks:
        if t[0] == 'V':
            vi += 1
            if vi == sv:
                # 강세 표시를 바로 앞 자음 묶음(첫 자음 하나) 앞에 둔다
                j = len(out)
                if j and out[-1][0] == 'C':
                    j -= 1
                out.insert(j, ('S', 'ˈ'))
            out.append(('V', V_IPA[t[1]]))
        else:
            if t[1] == 'n' and t[2] == 'ng':
                out.append(('C', 'ŋ'))
            else:
                out.append(('C', C_IPA[t[1]]))
    s = ''.join(x for _, x in out)
    # 겹자음은 하나로 (ss, ll, rr …): 한글 표기와 같게
    for c in 'bdgklmnprst':
        s = s.replace(c + c, c).replace(c + 'ˈ' + c, 'ˈ' + c)
    return s


VOICE = 'it-IT-Neural2-A'   # 이탈리아어 음성에 IPA로 발음을 지정한다 (시험에서 오류가 가장 적었음)


def tts_ipa(word):
    """합성에 넘기는 IPA. 이탈리아어 음성에 없는 ü는 한글 표기(휘·뒤)대로 wi, ŋ은 n으로."""
    return ipa(word).replace('y', 'wi').replace('ŋ', 'n')


def ssml(word):
    return f'<speak><break time="200ms"/><phoneme alphabet="ipa" ph="{tts_ipa(word)}">{word}</phoneme><break time="200ms"/></speak>'


def audio_name(word):
    """음성 파일 이름. 모음이 없는 생략형(δ’)은 소리 낼 수 없어 None."""
    t = tts_ipa(word)
    return pron.audio_name('gr:' + t) if any(v in t for v in 'aeiouy') else None


if __name__ == '__main__':
    tests = [('λόγος', 'ˈlogos'), ('υἱός', 'hyˈos'), ('θεόν', 'teˈon'), ('Ἰησοῦς', 'jeˈsus'), ('εὐαγγέλιον', 'juaŋˈgelion'),
             ('Χριστός', 'krisˈtos'), ('Ματθαῖος', 'maˈtaios'), ('ἐκκλησία', 'ekleˈsia'), ('ψυχή', 'psyˈke'),
             ('ἐγέννησεν', 'eˈgenesen'), ('Ἠσαΐας', 'esaˈias'), ('ἡμέρα', 'heˈmera'), ('ἐν', 'en')]
    bad = [(w, ipa(w), want) for w, want in tests if ipa(w) != want]
    print('틀림', bad) if bad else print(f'{len(tests)}/{len(tests)} 통과')
    assert tts_ipa('δύναμαι') == 'ˈdwinamai'
