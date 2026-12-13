"""공개 원본 자료를 앱용 데이터로 변환한다.

사용법: python build_data.py <원본 폴더> <출력 폴더>
원본 폴더: 책별 WLC xml(Gen.xml, Exod.xml…), 책별 MorphGNT txt(Jn.txt…), heb.js, grc.js, {korean,kjv}-{권}-{장}.json
"""
import json
import re
import sys
import unicodedata as ud
import xml.etree.ElementTree as ET
from pathlib import Path

import gr_audio
import pron

RAW, OUT = Path(sys.argv[1]), Path(sys.argv[2])
HERE = Path(__file__).parent
GLOSS_PATH = HERE / 'glosses_ko.json'
GLOSS = json.loads(GLOSS_PATH.read_text(encoding='utf-8')) if GLOSS_PATH.exists() else {}

# ---------- 히브리어 형태 코드 ----------
H_STEM = {'q': '칼', 'N': '니팔', 'p': '피엘', 'P': '푸알', 'h': '히필', 'H': '호팔', 't': '히트파엘',
          'o': '폴렐', 'O': '폴랄', 'r': '히트폴렐', 'm': '포엘', 'M': '포알', 'Q': '칼 수동',
          'k': '팔렐', 'K': '풀랄', 'l': '필펠', 'L': '폴팔', 'f': '히트팔펠', 'D': '니트파엘', 'j': '페알랄', 'i': '필렐',
          'u': '호트파알', 'c': '티프일', 'v': '히슈타펠', 'w': '니트팔렐', 'y': '니트포엘', 'z': '히트포엘'}
# 아람어 동사 줄기 (OSHB 코드가 히브리어와 다름)
A_STEM = {'q': '페알', 'Q': '페일', 'u': '히트페엘', 'p': '파엘', 'P': '이트파알', 'M': '히트파알', 'a': '아펠',
          'h': '하펠', 's': '사펠', 'e': '샤펠', 'H': '호팔', 'i': '이트페엘', 't': '히슈타펠', 'v': '이슈타펠',
          'w': '히트하펠', 'o': '폴렐', 'z': '이트포엘', 'r': '히트폴렐', 'f': '히트팔펠', 'b': '헤팔', 'c': '티펠',
          'm': '포엘', 'l': '팔펠', 'L': '이트팔펠', 'O': '이트폴렐', 'G': '이타팔'}
H_CONJ = {'p': '완료', 'q': '와우 연속 완료', 'i': '미완료', 'w': '와우 연속 미완료', 'h': '권유형', 'j': '지시형',
          'v': '명령형', 'r': '능동 분사', 's': '수동 분사', 'a': '부정사 절대형', 'c': '부정사 연계형'}
H_P = {'1': '1인칭', '2': '2인칭', '3': '3인칭'}
H_G = {'m': '남성', 'f': '여성', 'c': '공성', 'b': '양성'}
H_N = {'s': '단수', 'p': '복수', 'd': '쌍수'}
H_S = {'a': '절대형', 'c': '연계형', 'd': '한정형'}
H_ADJ = {'a': '형용사', 'c': '기수사', 'o': '서수사', 'g': '민족 형용사'}
H_PRON = {'d': '지시대명사', 'f': '부정대명사', 'i': '의문대명사', 'p': '인칭대명사', 'r': '관계대명사'}
H_PART = {'a': '긍정 불변화사', 'd': '정관사', 'e': '권유 불변화사', 'i': '의문 불변화사', 'j': '감탄사',
          'm': '지시 불변화사', 'n': '부정어', 'o': '목적격 표지', 'r': '관계사'}
H_SUF = {'d': '방향 접미사', 'h': '첨가 헤', 'n': '첨가 눈', 'p': '대명사 접미사'}
H_PREFIX = {'b': ('전치사 베', '~에'), 'c': ('접속사 베', '그리고'), 'd': ('정관사 하', '그'), 'k': ('전치사 케', '~처럼'),
            'l': ('전치사 레', '~에게'), 'm': ('전치사 민', '~로부터'), 's': ('관계사 쉐', '~하는'), 'i': ('의문사 하', '~인가')}


def pgn(code):
    """인칭·성·수 문자열을 차례로 풀어 쓴다."""
    parts = [H_P.get(code[0])] if code[:1] in H_P else []
    rest = code[1:] if parts else code
    if rest[:1] in H_G:
        parts.append(H_G[rest[0]])
    if rest[1:2] in H_N:
        parts.append(H_N[rest[1]])
    return parts


def hebrew_morph(code, aram=False):
    """형태 코드 조각 하나를 (품사, [분석]) 으로 바꾼다. aram: 아람어 줄기 이름을 씀"""
    pos, rest = code[0], code[1:]
    if pos == 'V':
        stem, conj, tail = rest[0], rest[1], rest[2:]
        out = [(A_STEM if aram else H_STEM)[stem], H_CONJ[conj]]
        if conj in 'rs':       # 분사: 성·수·상태
            out += [H_G.get(tail[:1]), H_N.get(tail[1:2]), H_S.get(tail[2:3])]
        elif conj in 'ac':
            pass
        else:
            out += pgn(tail)
        return '동사', [x for x in out if x]
    if pos == 'N':
        kind = rest[0]
        if kind == 'p':
            return '고유명사', [x for x in (H_G.get(rest[1:2]), H_N.get(rest[2:3])) if x]
        label = {'c': '명사', 'g': '민족 명사', 'x': '명사'}[kind]   # x: 단 5:25~28 메네·데겔·베레스
        return label, [x for x in (H_G.get(rest[1:2]), H_N.get(rest[2:3]), H_S.get(rest[3:4])) if x]
    if pos == 'A':
        return H_ADJ[rest[0]], [x for x in (H_G.get(rest[1:2]), H_N.get(rest[2:3]), H_S.get(rest[3:4])) if x]
    if pos == 'P':
        return H_PRON[rest[0]], pgn(rest[1:])
    if pos == 'R':
        return '전치사', ['정관사 결합'] if rest[:1] == 'd' else []
    if pos == 'C':
        return '접속사', []
    if pos == 'D':
        return '부사', []
    if pos == 'T':
        return H_PART[rest[0]], []
    if pos == 'S':
        return H_SUF[rest[0]], pgn(rest[1:])
    raise ValueError(code)


SUFFIX_GLOSS = {'1cs': '나의', '2ms': '너의', '2fs': '너의', '3ms': '그의', '3fs': '그녀의', '1cp': '우리의',
                '2mp': '너희의', '2fp': '너희의', '3mp': '그들의', '3fp': '그들의'}


def load_js_dict(path, var):
    src = path.read_text(encoding='utf-8')
    return json.JSONDecoder().raw_decode(src, src.index('{', src.index(f'var {var}')))[0]


LEX_HE = load_js_dict(RAW / 'heb.js', 'strongsHebrewDictionary')
LEX_HE['H6211b'] = {'lemma': 'עֲשַׂב', 'strongs_def': 'grass', 'kjv_def': 'grass.'}   # 스트롱 H6211 은 좀(עָשׁ)과 아람어 풀(עֲשַׂב)을 함께 묶음 (단 4:15)
LEX_GR = load_js_dict(RAW / 'grc.js', 'strongsGreekDictionary')
used, missing = {}, {}


def lex_entry(sid, lex):
    e = lex[sid]
    clean = lambda x: x.replace(' \ufffd', '').replace('\ufffd', '') if x else x   # 원본 사전의 깨진 글자 (H7578 kjv_def)
    used[sid] = {'lemma': e.get('lemma'), 'def': clean(e.get('strongs_def') or e.get('kjv_def')), 'kjv': clean(e.get('kjv_def')),
                 'ko': GLOSS.get(sid, '')}
    if sid not in GLOSS:
        missing[sid] = f"{e.get('lemma')} | {(e.get('strongs_def') or '').strip()[:60]} | {(e.get('kjv_def') or '')[:40]}"
    return GLOSS.get(sid, '')


def strip_marks(t):
    return ''.join(c for c in ud.normalize('NFD', t) if not ('֑' <= c <= '֯' or c in 'ֽֿ‍⁠'))


# OSHB에서 형태 부호와 표제어 수가 맞지 않는 곳: 삿 8:24 מִכֶּם, 13:14 צִוִּיתִיהָ, 21:24 הַהִיא
OSHB_FIX = {('AT', '1768'): ('ATr', '1768'), ('APf3bs', '1768'): ('ATr', '1768'), ('APf3cs', '1768'): ('ATr', '1768'),   # 다니엘 관계사 דִּי 의 부호가 빠지거나 다름
            ('APfxcs', '1768'): ('ATr', '1768'), ('APrxcs', '1768'): ('ATr', '1768'), ('AAafsa', '1768'): ('AC', '1768'),   # 단 4:26(아람어 4:23) דִּי 는 접속사
            ('AC/R/Sp1cs', 'c/m/4481'): ('AC/R/Sp1cs', 'c/4481'), ('AR/To', 'l'): ('AR/Sp2ms', 'l'),   # 단 3:29 וּמִנִּי, 4:25 לָךְ
            ('ANcfsd/Td', '6925'): ('AR/Sp3fs', '6925'),   # 단 7:7 קָדָמַיהּ (그 앞에)
            ('HNcmsc/Sp1cs', '5975'): ('HNcmsc/Sp1cs', '5977'), ('HNcmsc/Sp2ms', '5975'): ('HNcmsc/Sp2ms', '5977'),   # 단 8:17·10:11·11:1 명사 עֹמֶד (옴디, 옴데카)
            ('HR/Ncmsc', 'k/7080'): ('HR/Vqc', 'k/7080'),   # 겔 21:23 כִּקְסָם־ (키크솜, 케티브 כקסום)
            ('HR/Sp2mp', 'm/4480 a'): ('HR/Sp2mp', '4480 a'), ('HVpp1cs/Pp3fs', '6680'): ('HVpp1cs/Sp3fs', '6680'),
            ('HTd/Sp3fs', 'd/1931'): ('HTd/Pp3fs', 'd/1931'),
            ('HC/R', 'c/408'): ('HC/R', 'c/413'), ('HC/Tn', 'c/413'): ('HC/Tn', 'c/408')}   # 렘 51:3 וְאֶל 과 וְאַל 의 표제어가 뒤바뀜


# WLC·OSHB 부호가 틀린 곳: 왕하 18:27 מימֵי (모음 빠진 케레, 메메), 대상 3:1 דָויִד (요드 밑 히렉, 다비드),
# 대하 35:4 הָכִונוּ (케레 הָכִינוּ, 하키누), 대하 36:14 מְעָול (케레 מְעָל, 림올)
TEXT_FIX = {'הַ/שָּׁ֣וא': 'הַ/שָּׁ֣וְא',   # 슥 10:2 שָּׁוְא 슈와 빠짐
            'וַ/אעְשִׁ֑ר': 'וַ/אַעְשִׁ֑ר',   # 슥 11:5 וָאַעְשִׁר (바아쉬르)
            'הִֽלָּחֲמ֖/ו': 'הִֽלָּחֲמ֖/וֹ',   # 슥 14:3 הִלָּחֲמוֹ 홀렘 빠짐
            'וִּ/קְרָ֤א': 'וּ/קְרָ֤א',   # 욘 3:2 슈렉 와우에 히렉이 겹침
            '\u05e4\u05bc\u05b0\u05dc\u05b4\u05e9\u05c1\u05b0\u05ea\u05bc\u0597\u05d9\u05dd': '\u05e4\u05bc\u05b0\u05dc\u05b4\u05e9\u05c1\u05b0\u05ea\u05bc\u05b4\u0597\u05d9\u05dd',   # 암 6:2 히렉 빠짐
            'מימֵ֥י': 'מֵ֥ימֵי', 'דָויִ֔ד': 'דָוִ֔יד', 'וְ/הָכִ֥ונוּ': 'וְ/הָכִ֥ינוּ', 'לִ/מְעָול': 'לִ/מְעָל',
            'וַ֠/תָּבוֹאינָה': 'וַ֠/תָּבוֹאנָה', 'נִקְרֵ֨אתי֙': 'נִקְרֵ֨אתִי֙',
            'יַחֲרִ֑ישׁו': 'יַחֲרִ֑ישׁוּ',
            'וּ/שְׁלם': 'וּ/שְׁלָם',
            'הְֽ֭/מִ/יָּמֶי/ךָ': 'הֲֽ֭/מִ/יָּמֶי/ךָ',
            'הְֽ֭/תַרְעִישֶׁ/נּוּ': 'הֲֽ֭/תַרְעִישֶׁ/נּוּ'}   # 에 4:4, 4:11, 욥 11:3 (יַחֲרִישׁוּ), 22:21 (וּשְׁלָם), 38:12·39:20 (의문사 הֲ) WLC 특이 철자


# 한 스트롱 번호에 묶인 동음이의어. OSHB 표제어의 글자(a, b, c …)로 갈라 뜻을 따로 줌 (TBESH·BDB와 대조, 자주 쓰는 히브리어 2,500낱말 안에서만)
H_HOM = {'1004a': '사이, 곳', '5892a': '분노, 놀람', '5869b': '샘', '3651a': '옳은, 진실한', '7218b': '로스', '6963b': '가벼움',
          '2416b': '친족', '2416c': '짐승, 생물', '2416d': '무리, 떼', '2416e': '생명, 삶', '6635a': '군대, 무리', '6635b': '만군, 군대',
          '7227b': '장관, 우두머리', '4427b': '깊이 생각하다', '5674b': '분노하다, 노하다', '6030a': '부르짖다', '6030c': '노래하다', '176b': '욕구',
          '6485b': '물목, 계산', '5930b': '계단, 층계', '4057a': '입', '520b': '터, 기초', '2617b': '수치, 욕', '7235b': '활을 쏘다',
          '3559b': '타격', '899a': '궤휼, 배신', '5800b': '중수하다, 보수하다', '2691b': '마을, 촌', '7311b': '벌레가 생기다', '352b': '문벽, 기둥',
          '352c': '영웅, 우두머리', '352d': '상수리나무, 큰 나무', '3898b': '먹다, 삼키다', '1984a': '비추다, 빛나다', '1984c': '미치다, 오만하다', '7462c': '사귀다, 벗하다',
          '7462d': '친구가 되다', '5608b': '서기관', '6605b': '새기다, 조각하다', '2490a': '찌르다, 상하게 하다', '2490b': '피리를 불다', '227b': '옛적, 그때부터',
          '5178b': '누추한 것, 음욕', '5483a': '제비', '5387b': '안개, 구름', '3581a': '육지 악어, 도마뱀', '6999b': '분향', '6999c': '향단',
          '7999b': '화목하다, 화친하다', '6862a': '좁은, 급한', '6862b': '환난, 고난', '6862d': '부싯돌', '3722b': '칠하다', '7489b': '깨뜨리다, 부수다',
          '3499b': '줄, 활줄', '1481b': '모이다, 분쟁을 일으키다', '1481c': '두려워하다', '3667b': '장사, 상인', '2491b': '더러운, 속된', '1197b': '어리석다, 우준하다',
          '3885b': '원망하다', '6031a': '수고하다, 애쓰다', '1471b': '고임', '1419b': '하그돌림', '4480b': '분깃', '1121b': '브노',
          '6213b': '어루만지다', '3384a': '쏘다',
         '2603b': '혐의하다, 역겹다', '2114b': '싫다, 역겹다', '6186b': '값을 정하다, 세금을 매기다', '3988b': '흐르다, 녹아 사라지다',
         '2654b': '치다 (꼬리), 휘다', '2470b': '간구하다, 은혜를 구하다', '3669b': '상인, 장사하는 자', '6869c': '대적, 적수',
         '2790a': '밭 갈다, 새기다, 꾀하다', '7673b': '안식을 지키다', '441a': '친구, 순한', '953b': '우물',
         '2506b': '호리는 말, 매끄러움', '6327b': '파괴하는 자', '6327c': '넘치다, 흘러넘치다', '6327d': '부서뜨리다, 부스러뜨리다',
         '4853b': '경고, 말씀', '2505b': '미끄럽다, 아첨하다', '6743a': '크게 임하다, 내리다', '4116b': '예물을 드리다, 값을 치르다',
         '7919b': '엇바꾸다, 어긋매끼다', '2256b': '해산의 고통, 산고', '2256c': '연락, 묶음', '2256d': '멸망',
         '1109b': '빌르암', '2342b': '견고하다, 오래가다', '8163a': '털이 많은', '8163c': '염소 귀신, 들염소',
         '6571a': '말, 군마', '4060b': '세금', '1254b': '살지게 하다', '7105b': '가지',
         '5945a': '윗, 높은', '6887': '환난을 당하다, 괴롭다', '6887a': '묶다, 싸다', '6887b': '괴롭게 하다, 곤고하다',
         '6887c': '해산의 고통을 겪다', '6887d': '대적하다, 괴롭히다', '6887e': '적수가 되다, 투기하게 하다', '2763b': '코가 일그러지다',
         '6565b': '갈라지다, 나누다', '5234b': '남인 체하다, 낯설게 대하다', '7114a': '짧다, 조급하다', '6960b': '모이다',
         '4609a': '생각, 마음에 일어나는 것', '2502b': '무장하다, 견고하게 하다', '7356a': '태, 자궁', '5749a': '붙들다, 두르다',
         '657b': '발목', '1101b': '먹이를 주다', '2717b': '황폐하다, 헐다', '2717c': '치다, 쳐죽이다',
         '2778b': '겨울을 나다', '2778c': '정혼하다', '6677b': '목걸이, 구슬 꿰미', '8336a': '대리석, 흰 돌',
         '2764b': '그물', '5035a': '가죽 부대, 항아리', '5130a': '뿌리다', '6696b': '대적하다, 괴롭게 하다',
         '6696c': '만들다, 빚다',
         '5344b': '훼방하다 (모독하다)', '4229b': '닿다, 이르다', '4229c': '골수가 가득하다, 기름지다', '6524b': '발하다, 돋다',
         '6524c': '날다', '5401b': '갖추다, 잡다', '5116b': '거하는, 거하는 여자', '3563b': '부엉이',
         '5518b': '가시, 가시나무', '8227a': '사반 (바위너구리)', '8615a': '줄 (끈)', '2859a': '장인',
         '5592a': '그릇, 대야, 주발', '6643b': '노루', '3715b': '촌, 마을', '5090b': '슬피 울다',
         '2563b': '무더기, 쌓임', '2563c': '호멜 (용량 단위)', '5774b': '어둡다, 어두움', '2492a': '강해지다, 고치다',
         '2513b': '매끄러움, 아첨, 호리는 말', '7110b': '거품, 꺾인 가지', '4541b': '덮는 것, 휘장, 이불', '6601a': '창대하게 하다, 벌리다',
         '2530b': '보배, 귀한 것', '8433a': '책벌, 징벌', '7136b': '들보를 얹다', '2254b': '멸하다, 헐다, 상하다',
         '2254c': '해산의 고통을 겪다, 낳다', '6341b': '얇은 판', '3867b': '꾸어 주다, 빌려주다', '5258b': '세우다, 세움을 입다',
         '5034a': '업신여기다, 욕되게 하다', '5526a': '둘러막다, 에워싸다', '5526c': '짜다, 조직하다', '5526d': '막는 기구, 방패',
         '5526f': '엮다, 짜다', '6672b': '창 (빛 드는 곳)', '7921b': '자식을 잃은', '7921c': '열매 맺지 못하다, 낙태하다',
         '5137b': '놀라게 하다, 뿌리다', '4686a': '그물, 올무', '6793a': '갈고리', '6793b': '서늘함, 찬 기운',
         '5633b': '축 (바퀴)', '5310b': '흩어지다, 퍼지다', '7050a': '물매, 물맷돌', '8138b': '다시 하다, 거듭하다',
         '2094a': '빛나다', '7737b': '두다, 세우다', '8577a': '시랑 (들개), 이리',
         '5953b': '다시 따다, 이삭 줍듯 하다', '5953c': '아이', '5953d': '더럽히다, 꽂다', '2186b': '악취가 나다',
         '7488a': '푸르다', '2363b': '즐거워하다', '6957a': '교훈, 줄', '6105b': '(눈을) 감다',
         '7991a': '되 (분량), 다량', '7991b': '경쇠 (악기)', '5362a': '베다, 찍다', '4945b': '마실 것, 물 댐',
         '6612b': '어리석음', '7641a': '큰 물, 하수', '8088a': '소리', '2532b': '보배로운, 좋은',
         '2742b': '판결', '2742c': '해자 (도랑)', '2742d': '정금, 금', '2006b': '그러므로',
         '4118a': '빠른, 급한', '6679b': '양식으로 취하다', '6087b': '만들다, 형상을 빚다', '5753a': '굽게 하다, 구부러지다',
         '3724b': '역청', '3724c': '고벨화 (헤나 꽃)', '3724d': '촌락, 마을', '5844b': '단단히 싸다, 붙잡다',
         '3738a': '찌르다 (또는 사자처럼)', '4869b': '미스갑', '6718b': '양식, 먹을 것', '3733a': '안장',
         '3733b': '초장, 목장', '6544a': '영솔하다, 두령이 되다', '5492b': '수바', '5391b': '이자를 받다 (이식을 취하다)',
         '4911a': '같다, 비기다', '7997a': '뽑다, 빼내다', '2721b': '황폐, 황무지', '5848a': '돌이키다',
         '5848b': '덮이다, 입다', '6731b': '날개', '6154b': '씨실 (가로 실)', '7423b': '게으름, 태만',
         '5697b': '에글랏', '5640b': '물리치다, 막다', '7602b': '삼키다, 짓밟다', '1250b': '들, 빈 들',
         '4478b': '무엇', '6016b': '오멜 (곡식 되)', '6286b': '가지를 다시 살피다',
         '7411b': '속이다', '7751b': '노 젓다, 사공', '5273b': '노래 잘하는, 아름다운 소리의', '7280a': '격동하다, 흉용하게 하다',
         '7280c': '굳어지다, 아물다', '7722a': '멸망시킴, 훼파', '3713b': '서리', '2902b': '가려지다 (눈이)',
         '4723a': '떼, 구에 (지명)', '4723b': '소망', '6735a': '사자 (보냄받은 자)', '6735b': '돌쩌귀',
         '4938a': '의지하는 것', '7623a': '진정시키다, 억제하다', '2836b': '가름대로 잇다', '8585b': '치료, 아묾',
         '4759b': '거울', '6049a': '구름으로 덮다', '5327b': '황폐하게 되다, 무너지다', '5737a': '정렬하다',
         '5737b': '김매다', '2048a': '조롱하다', '5606b': '족하다', '6872b': '작은 돌, 알갱이',
         '1524b': '또래, 같은 나이', '4916b': '보냄, 예물', '5144b': '나실인으로 살다, 구별하다', '5710a': '지나가다, 벗다',
         '8302a': '창 (작살)'}

# OSHB 글자만으로 갈리지 않아 단어 번호(id)로 정하는 곳
H_HOM_ID = {**dict.fromkeys(('13d68', '09Lda', '09nHP', '09CnU', '09Hiu', '14rpi', '122ww', '12shv', '23xrs', '18HDj', '19a9C', '19bdj', '02Xp8'), '쏘다, 던지다'),
            '02orU': '먹이다, 뜯게 하다', '02zFe': '먹이다, 뜯게 하다',   # 출 22:5
            '233Wn': '먹다',   # 사 11:7
            '26fM1': '더럽히다', '04Nvz': '파하다, 더럽히다',   # 겔 39:7, 민 30:2
            **dict.fromkeys(('01Dwm', '01q4j'), '갈빗대'),
            **dict.fromkeys(('01ti5', '01pFJ', '01W9E', '01fZ4', '01xyV', '01f9w', '01ZkS', '055Ae', '1069b', '111Ae', '14to2', '16don', '165tD'), '들, 평지'),
            **dict.fromkeys(('01ANL', '01eax', '02Ywb', '02fQE'), '줄기'),
            **dict.fromkeys(('01bxM', '01h9i', '0195N', '01uzG', '039DU', '06eep'), '자루'),
            **dict.fromkeys(('02UM1', '05jRX', '18RLf', '19bPu', '23pid', '23N7b', '23sBq', '32emQ'), '벌레, 지렁이'),
            **dict.fromkeys(('027iD', '02EtH', '02Fzq', '02N4G', '02CBW', '02FaA', '02Uvg', '02VKr', '02K2P', '02rc3', '025jD', '02HSW', '02iyu', '02EPB', '02hoy', '02966', '026Qc', '02AD8', '02kcn', '02hEj', '02adM', '024TX'), '가지'),
            **dict.fromkeys(('02ciB', '073Ju', '09sYq', '09ZNU', '13p3k', '20QTj', '24PeF'), '덩이, 조각'),
            **dict.fromkeys(('02sqH', '22pYb', '23gUH', '24Vib', '26QrB'), '창포, 향초'),
            **dict.fromkeys(('03JW8', '03zkS', '037Wn', '03wpC', '047DK', '0995S', '09Zed', '094Xh', '09iu9', '12FJD', '13v2Y', '17ACh', '17EDP', '24Xup', '24zQP', '24MgK', '24h45', '307Xe'), '삼촌, 숙부'),
            **dict.fromkeys(('09kMS', '09SHs', '10TuB', '11Mv3', '111j8', '117pC', '119V6', '12zMh', '12aY7', '12g5W', '121bX', '12L4J', '124M4', '128Rs', '12w3L', '12ri9', '12Vqm', '1463g', '14yfj', '14kbD', '145ZR', '14crF', '14T9e', '16F1H', '30S4e'), '모반하다, 공모하다'),
            **dict.fromkeys(('18zfB',), '어깨뼈'),
            **dict.fromkeys(('20Vcq', '22aPd', '22qCU', '22LZD', '22ufm', '22eNB', '26b8e', '26Jy1'), '사랑'),
            **dict.fromkeys(('226t4',), '꿀송이'),
            **dict.fromkeys(('23Lmc',), '저울'),
            **dict.fromkeys(('2636t', '265SJ', '26E7p', '261Ps', '26hsL', '268zq', '26Gr2', '26p9e', '26rRq', '264Q9', '268wP', '26gFR', '26QgU', '26MkT', '264Rj', '26XoM', '26yXz', '26AYG', '268d5', '26VwN'), '장대, 갈대'),   # 겔 40~42장
            **dict.fromkeys(('02fBv', '06tuE', '09X8e', '188m3', '20Kzw', '20zRe', '23gEr', '28nxs', '28xhx'), '묶다, 싸다'),
            **dict.fromkeys(('09wLi', '20Mjg', '20kfR', '20tFU', '20n6o', '209Xx', '20VX8'), '꾀하다, 도모하다'),
            '10fdx': '가두다, 묶다', '23yp2': '좁다', '24DDp': '새기다', '09oAR': '넘겨주다, 붙이다', '05Vnb': '오해하다', '24T7P': '낯설게 만들다, 불결케 하다', '20D9w': '꾸미다, 감추다',
            **dict.fromkeys(('01wjj',), '큰 물고기, 큰 바다 짐승'),
            **dict.fromkeys(('01xVG', '01mwg', '01YS7', '01P6r'), '쓸어버리다'),
            **dict.fromkeys(('01wLg', '01bKv', '01v6S', '01aGL', '02L4k'), '자, ~하자'),
            **dict.fromkeys(('01iwP', '14Grz', '18rTe'), '통역하다, 중보, 사신'),
            **dict.fromkeys(('028xG', '02xoF', '02xGb', '05pUz', '19BoX'), '뱀'),
            **dict.fromkeys(('02sau', '021Ky', '10jnA', '19i4K'), '쇠하다, 기진하다'),
            **dict.fromkeys(('02Spd', '067BX', '06Jbv', '06nm5', '06Rij', '06dpu'), '양각, 나팔'),
            **dict.fromkeys(('02vhf', '02RKt', '04C7D'), '밑판, 줄기'),
            **dict.fromkeys(('02Bsf', '02G7d', '03Hdk'), '성패, 관'),
            **dict.fromkeys(('02dAz', '02N5e', '03Ptj', '04185', '04ExS', '12id5'), '곁, 옆'),
            **dict.fromkeys(('03iuc', '03Wz8', '03Lgc', '11HG8', '18qti', '26m7K'), '씻다'),
            **dict.fromkeys(('033YR', '04LXw', '043Gd', '048xp', '04sGR', '04CRu', '04mn4', '04RAc', '04MpA', '04oeq', '04GpM', '04BD2', '04agt'), '구별, 거룩히 구별함'),
            **dict.fromkeys(('03wi6',), '훼방하다 (모독하다)'),
            **dict.fromkeys(('04fgo', '24bVT'), '머리털'),
            **dict.fromkeys(('04Do2',), '부추'),
            **dict.fromkeys(('04DWM', '04BkX', '09dSD', '10BWE', '11jMY', '11SLZ', '11Upo', '11HhN', '19n2R'), '대적, 막는 자'),
            **dict.fromkeys(('04gmT', '04Ncu', '18sCi', '20hzi', '203BN'), '저주하다'),
            **dict.fromkeys(('04rBA', '07ZFU', '10jKd', '17UeD', '19kof', '19cG9', '232Bq', '23MpC'), '생각하다, 꾀하다'),
            **dict.fromkeys(('05J61',), '장모'),
            **dict.fromkeys(('05yxa', '16zjv', '196iw', '20duL', '23xjx'), '꾸다, 빌리다'),
            **dict.fromkeys(('07o6W', '073w9'), '긁어내다, 뜨다'),
            **dict.fromkeys(('07yF8', '16CYW', '16qbn', '20AuX', '23wmf', '23Quh', '23ZQR', '23CQq', '24Prq', '24SRf', '24ZKp'), '은장색, 금장색'),
            **dict.fromkeys(('09q8j', '11XS1', '11m3C', '11Kqz', '11Y9M', '14hg2', '14xV8', '14Gis'), '변장하다'),
            **dict.fromkeys(('10WTP', '19gza'), '같게 하다'),
            **dict.fromkeys(('11CG8',), '문짝'),
            **dict.fromkeys(('12ikj', '12w49', '18Pez', '187nu', '23aYa', '35eK3', '37AYg'), '뚫다, 꿰다'),
            **dict.fromkeys(('15LxY', '27PfQ', '27JzQ', '27MnD', '27QTj', '27rhu', '279Gr', '27fZr', '27taS', '27rMp', '276uw', '27XSa', '27Y8E', '27gUg', '271hG', '27qbi', '27tip', '27ry1', '27CEB', '271pu'), '세우다'),
            **dict.fromkeys(('16F1s', '16dns', '18DJM'), '범죄하다, 악을 행하다'),
            **dict.fromkeys(('17QwM', '1789f'), '다르다'),
            **dict.fromkeys(('17BFZ',), '옮기다'),
            **dict.fromkeys(('18YQ8', '18gPB', '19tDj', '23x4e', '24Cwi', '24wuh', '24vEK', '24zHJ', '3493F'), '위로하다, 불쌍히 여기다'),
            **dict.fromkeys(('18W24', '19t82', '19zeo', '19i6g', '19cML', '19Zx3', '235XD', '233jP', '24GtD', '24UZE', '24vkr', '24VRR', '269h4', '32iDs', '38J24'), '물결, 파도'),
            **dict.fromkeys(('191bx',), '꺾이다'),
            **dict.fromkeys(('19evq',), '베다'),
            **dict.fromkeys(('19bBd', '19yUn', '19qVq'), '끊다, 멸하다'),
            **dict.fromkeys(('19X3T',), '고요하게 하다'),
            **dict.fromkeys(('202si',), '미련하게 행하다'),
            **dict.fromkeys(('226n2', '22m55', '22Ekx', '22iCi', '22Mjg', '22YLn', '23aVX', '23UJc', '23BJt', '24nRw', '243b7', '24iJP', '245Ga', '24ua2', '29Ttm'), '신부'),
            **dict.fromkeys(('22mdR',), '우물, 샘'),
            **dict.fromkeys(('23kLe',), '평평하게 하다'),
            **dict.fromkeys(('23SNK',), '맹약'),
            **dict.fromkeys(('23kL7',), '견디다, 가라앉히다'),
            **dict.fromkeys(('23c1S',), '진흙, 회삼물'),
            **dict.fromkeys(('24xWu',), '탄식하다'),
            **dict.fromkeys(('26x5W',), '서로 닿다'),
            **dict.fromkeys(('278m3', '27jwC', '27mxY'), '은총받은 (귀히 여김받은)'),
            **dict.fromkeys(('27EPM',), '좋은 (떡)'),
            **dict.fromkeys(('28aNN',), '맺다'),
            **dict.fromkeys(('30fv8',), '낚시, 갈고리'),
            **dict.fromkeys(('383Rx',), '잔'),
            '20swM': '벌리다', '20Yoy': '속이다, 꾀다',
            **dict.fromkeys(('01Ufy',), '꾀다'),
            **dict.fromkeys(('01JoL',), '들림, 받아들임'),
            **dict.fromkeys(('01ZCU', '022Nj', '264Zx', '37Gq9', '37C32'), '그치다, 막히다'),
            **dict.fromkeys(('019sB', '13yNB'), '마대'),
            **dict.fromkeys(('01d1n', '26uET'), '물이 넉넉함, 물 댐'),
            **dict.fromkeys(('01EVf',), '거느리고 나가다'),
            **dict.fromkeys(('01z1r', '19gAL', '19biA', '252Z3'), '쇠하다, 늙다'),
            **dict.fromkeys(('01C2M', '0144e'), '감히 ~하다'),
            **dict.fromkeys(('01f8Y', '14jS9', '23zem', '23Qc3'), '쏟다, 비우다'),
            **dict.fromkeys(('01QQx', '048MY', '19cn3'), '천만'),
            **dict.fromkeys(('01tDj', '01Zu2', '027zA', '045in', '13zfc', '1364X'), '하녹'),
            **dict.fromkeys(('01ydG',), '서로 싸우다'),
            **dict.fromkeys(('01ZgR',), '종용한'),
            **dict.fromkeys(('01Rwc', '01Rcj'), '직분, 자리'),
            **dict.fromkeys(('01nSj', '01ApH', '0148S', '10mrd'), '음식, 식물'),
            **dict.fromkeys(('016Lt', '18nKy', '18S2M', '19pGd', '35n5f'), '위엄, 존귀'),
            **dict.fromkeys(('01b97', '04Jkx', '052DY', '07qcU', '19ioA', '19fJr', '23siY'), '치리자, 치리자의 지팡이'),
            **dict.fromkeys(('01zaz', '05qmg'), '구별된 자'),
            **dict.fromkeys(('02hyH', '02dip'), '남편'),
            **dict.fromkeys(('02nfi',), '쉬게 하다'),
            **dict.fromkeys(('026HC', '09Ggv', '19fsb', '25B6c', '25hS1', '25G6E', '254LW'), '행하다'),
            **dict.fromkeys(('02SEN', '03sA8', '19zMh', '26Yvd', '26aoZ', '267C8', '26QcW', '26tU5'), '(칼을) 빼다'),
            **dict.fromkeys(('02goP',), '음식'),
            **dict.fromkeys(('021Sg', '02rVy', '02GTc', '13u4c'), '물리는 것 (보석)'),
            **dict.fromkeys(('027v5', '02S6e', '02vZf', '02AGb', '02qAb', '028y7'), '턱 (상 가장자리)'),
            **dict.fromkeys(('02wGB',), '온전한, 합한'),
            **dict.fromkeys(('027jV', '025Zr', '03zuz'), '패 (금패)'),
            **dict.fromkeys(('023ra', '02eE3', '14HKK', '20D8e'), '방자하다, 방자하게 하다'),
            **dict.fromkeys(('026eW', '04in1', '05KuJ', '05Qy5', '14K4a'), '칠칠절, 주간'),
            **dict.fromkeys(('02bDJ', '02pqD', '04c5N', '042VS', '09k7w'), '수종들다, 봉사하다'),
            **dict.fromkeys(('02Ync', '03717', '07zuk'), '벌여 놓은 것, 줄'),
            **dict.fromkeys(('03vLv', '03sKq', '12hmQ'), '햇곡식, 생 이삭'),
            **dict.fromkeys(('03fze', '03LWF', '035ZR', '04GKS'), '(머리를) 풀다'),
            **dict.fromkeys(('03Xva', '036Us', '03LPw', '031BC'), '얕은, 우묵한'),
            **dict.fromkeys(('03x31',), '둥글게 깎다'),
            **dict.fromkeys(('03Df2', '03Csz'), '다스리지 아니한 포도나무'),
            **dict.fromkeys(('04Fzq', '04Yh5'), '장대'),
            **dict.fromkeys(('04d7j',), '징계, 경고'),
            **dict.fromkeys(('045wY', '166fj'), '후르'),
            **dict.fromkeys(('05Mnv',), '시작하다'),
            **dict.fromkeys(('05mMJ', '18ssA', '18dCM', '19zBF'), '황무지, 광야'),
            **dict.fromkeys(('069gc', '06AaT', '06SLw', '07RXg', '07v5z', '07CZB'), '샘'),
            **dict.fromkeys(('0668n',), '라빠'),
            **dict.fromkeys(('06Thc', '07eyL', '07sgw'), '결심하다'),
            **dict.fromkeys(('06yXY', '06srN', '13KhN', '13YsR', '13PmK', '1442a', '14xAC', '14yxK'), '그핫 가족'),
            **dict.fromkeys(('07qwa',), '방백'),
            **dict.fromkeys(('071ME', '13dAy', '18vD2', '18gwY', '19gdi', '199YC', '20yeG'), '말하다'),
            **dict.fromkeys(('07T3A', '07G4w', '07Una'), '마름'),
            **dict.fromkeys(('07zc3', '18EKG', '19JGF', '19mH6', '19HHu', '23Ks2', '24Ct5'), '기름, 기름진 것'),
            **dict.fromkeys(('07YCX', '19aNE', '21vkF', '21RRT', '26nzB'), '깨뜨리다, 부러지다'),
            **dict.fromkeys(('07Bjn',), '십볼렛'),
            **dict.fromkeys(('0752Z', '13um7', '134fq', '13ayp', '13CYo', '13wpi', '13CUd', '13YL7'), '게르손'),
            **dict.fromkeys(('07FaZ', '07h5B'), '치솟는 연기'),
            **dict.fromkeys(('097nT', '19P6c', '24TKa', '24bXE'), '가두다'),
            **dict.fromkeys(('09wtg', '09Npq', '23Sfp', '2345N', '23ws8', '23ijB', '23riC', '23Rwt', '23dgS', '23Qen', '23Y6o'), '헛된 것, 공허'),
            **dict.fromkeys(('09FNm', '096xK'), '번뇌하게 하다'),
            **dict.fromkeys(('092xh', '09uAt', '09eAq'), '진영'),
            **dict.fromkeys(('09PpB',), '시험 삼아 ~하다'),
            **dict.fromkeys(('09Upk', '18JqX', '25yMS'), '과녁'),
            **dict.fromkeys(('09gQV', '095Y1', '09SP2', '09k6M'), '벧산'),
            **dict.fromkeys(('109Qh', '10TKy', '23vHo', '24NgW', '24LU7', '24KeN', '30mxT', '30NA7', '33nF8'), '여름 실과'),
            **dict.fromkeys(('10cbQ',), '아히마하스'),
            **dict.fromkeys(('10Y9V', '11LA6', '198GR', '23frn', '25W7V', '34w6u'), '성곽, 외성'),
            **dict.fromkeys(('10Pkt', '198w5', '33sgn'), '견고한 곳, 숨은 곳'),
            **dict.fromkeys(('10Mw5', '13eUm'), '군장, 두목'),
            **dict.fromkeys(('11M2B',), '그렇게'),
            **dict.fromkeys(('12PP6', '12nEK', '12P8j'), '여호람'),
            **dict.fromkeys(('12Zvs', '23DwY', '23euf', '23pvS'), '상하다, 꺾이다'),
            **dict.fromkeys(('12TDg',), '맛다니야'),
            **dict.fromkeys(('12XYP', '24QES'), '모집하다, 초모하다'),
            **dict.fromkeys(('12J3v', '12HnG'), '느다니야'),
            **dict.fromkeys(('13zjv', '23AGX'), '다스리다'),
            **dict.fromkeys(('13KEn',), '림모노'),
            **dict.fromkeys(('13Pv1', '13pov', '13RQq', '13xa7', '14kGg', '14Ve9'), '여리못'),
            **dict.fromkeys(('13JA2', '13V6c', '13N5y', '16AHL'), '택하다, 뽑다'),
            **dict.fromkeys(('13t9h',), '게르솜'),
            **dict.fromkeys(('13uTK',), '해치다'),
            **dict.fromkeys(('14QAE', '19nnJ', '196p4'), '행사, 행한 일'),
            **dict.fromkeys(('14z6T', '14FRQ', '30bh3'), '세, 세금'),
            **dict.fromkeys(('14vyC',), '요아하스'),
            **dict.fromkeys(('14DtU', '14poL', '15vin'), '여우엘'),
            **dict.fromkeys(('14EBN', '14PYi'), '여후엘'),
            **dict.fromkeys(('14SH8', '19KwK'), '은택, 은혜'),
            **dict.fromkeys(('157pu',), '두목'),
            **dict.fromkeys(('15YWx',), '아달리야'),
            **dict.fromkeys(('15P8j',), '에랴십'),
            **dict.fromkeys(('16oX6',), '감옥'),
            **dict.fromkeys(('17wNS', '246md', '26w2M'), '예물, 선물'),
            **dict.fromkeys(('18k3m', '23gg9', '29gc8', '30r7r'), '끊다, 상하다'),
            **dict.fromkeys(('18FHa', '18eSY'), '매매하다, 흥정하다'),
            **dict.fromkeys(('18eRQ',), '벗기다, 썩다'),
            **dict.fromkeys(('181Ae', '231aV'), '누리다, 지내다'),
            **dict.fromkeys(('18RUB',), '가죽 부대'),
            **dict.fromkeys(('18y3p',), '일어남'),
            **dict.fromkeys(('18QTt', '23W3R'), '날카로운'),
            **dict.fromkeys(('19cHm',), '멸시하다, 비웃다'),
            **dict.fromkeys(('19Bbn', '23GNw', '23rML', '24fTE', '24wwe', '24TX5', '24Hiu', '295eq'), '신랑'),
            **dict.fromkeys(('19ebC',), '어린 양'),
            **dict.fromkeys(('19r3M',), '퍼지다, 무성하다'),
            **dict.fromkeys(('19xaJ', '26ZZu'), '은밀한 것'),
            **dict.fromkeys(('19r7x', '19h46'), '근심하다, 탄식하다'),
            **dict.fromkeys(('19es7', '1988f', '23nFs', '36khc'), '드리다 (예물을)'),
            **dict.fromkeys(('19ixP', '20e37', '20vBq', '24Ygj'), '육체, 몸'),
            **dict.fromkeys(('1911V',), '세우다'),
            **dict.fromkeys(('19BkJ', '19CAy', '33xp4', '33HoD'), '고기, 살'),
            **dict.fromkeys(('19tyx', '19NW2'), '헐다, 훼파하다'),
            **dict.fromkeys(('19dKc',), '버려두다'),
            **dict.fromkeys(('19DLa', '19KeN', '19obi'), '건지다, 구하다'),
            **dict.fromkeys(('20pMW', '206E3'), '다니다, 행하다'),
            **dict.fromkeys(('20GX8', '20H1T', '20YBK', '206Zy', '20iGP', '20qtY'), '말하다, 뱉다'),
            **dict.fromkeys(('20wY4', '20qrz'), '안전하다'),
            **dict.fromkeys(('20aYb',), '아름다운 것, 탁월한 것'),
            **dict.fromkeys(('203wd', '23Gpp', '23roj', '23t52'), '인도하다'),
            **dict.fromkeys(('21skP', '38Djb', '38vAa'), '그릇, 주발'),
            **dict.fromkeys(('22mwU',), '얼굴을 가리다'),
            **dict.fromkeys(('238ro',), '바르게 하다, 도와주다'),
            **dict.fromkeys(('232fr', '25xY3', '38k23'), '마치다, 이루다'),
            **dict.fromkeys(('23c8R', '30kA7'), '타작 기구'),
            **dict.fromkeys(('238D6',), '돛'),
            **dict.fromkeys(('23wBW',), '재다'),
            **dict.fromkeys(('23QcW',), '지도하다'),
            **dict.fromkeys(('23N4B', '243ER'), '갈다, 마광하다'),
            **dict.fromkeys(('23z6F', '24AS3'), '나누어 주다, 떼다'),
            **dict.fromkeys(('24ZHY',), '기호, 신호'),
            **dict.fromkeys(('24Toy', '37YWU'), '가뭄'),
            **dict.fromkeys(('25LZU',), '경고, 묵시'),
            **dict.fromkeys(('25Atm',), '상하게 하다'),
            **dict.fromkeys(('25j2a',), '존귀한 자'),
            **dict.fromkeys(('26XXt', '26Fdw', '26iCq'), '공성퇴'),
            **dict.fromkeys(('26t2E', '26nMK', '26Vtr', '263Jb', '26mzL', '26dyW', '26fqE', '26eDa', '269xc'), '공평하다'),
            **dict.fromkeys(('27nDr', '27Gq2', '274AV', '27vD2'), '나팔'),
            **dict.fromkeys(('27ANN',), '대략 (요지)'),
            **dict.fromkeys(('27r7k', '27EVD', '2774j'), '간수하다, 봉함하다'),
            **dict.fromkeys(('274nS',), '마치다, 그치다'),
            **dict.fromkeys(('274Sd', '27Njp', '27wzt', '27d4U'), '지위, 자리'),
            **dict.fromkeys(('30GBT', '36CBH'), '기둥 머리'),
            **dict.fromkeys(('36Xjv',), '짐'),
            **dict.fromkeys(('01UXS',), '불어넣다'),
            **dict.fromkeys(('01NDi', '07Tmv', '07QCd', '11zEv', '19Y5R'), '힘을 돕다, 쾌활케 하다'),
            **dict.fromkeys(('01BHc',), '농담하다'),
            **dict.fromkeys(('01q5z',), '기둥'),
            **dict.fromkeys(('016vQ', '01nU4', '01tam'), '희롱하다'),
            **dict.fromkeys(('01Ljx',), '끓이다, 쑤다'),
            **dict.fromkeys(('01j3N',), '껴안다, 희롱하다'),
            **dict.fromkeys(('01L6D',), '먹이다, 공급하다'),
            **dict.fromkeys(('02dns', '26Ky7'), '근심하다'),
            **dict.fromkeys(('02AKQ',), '자고하다'),
            **dict.fromkeys(('029dQ', '06u5G'), '(혀를) 놀리다'),
            **dict.fromkeys(('02fkM',), '묵이다'),
            **dict.fromkeys(('02Wbq', '02gaM'), '마주 대하다'),
            **dict.fromkeys(('02Jp3', '04kbN'), '재를 치우다'),
            **dict.fromkeys(('02FcP',), '뛰놀다'),
            **dict.fromkeys(('03RrX',), '눈썹'),
            **dict.fromkeys(('03ukG',), '베임을 당하다'),
            **dict.fromkeys(('03eGQ', '03pDi'), '줄'),
            **dict.fromkeys(('04xRR', '13wJN', '13fMQ', '13HNg', '1522j'), '말리'),
            **dict.fromkeys(('04iWk', '04x2c', '19vQR', '23CNe', '24rmU', '26pu1'), '삭도, 칼'),
            **dict.fromkeys(('04g9U',), '높이 든'),
            **dict.fromkeys(('04vJZ',), '번민하다'),
            **dict.fromkeys(('04A8N', '047ro'), '버릇이 있다'),
            **dict.fromkeys(('04VQ3', '04Cuc', '13rZH', '13zg2'), '에르'),
            **dict.fromkeys(('04z9p',), '리블라'),
            **dict.fromkeys(('05CNj',), '세 구역으로 나누다'),
            **dict.fromkeys(('05kG8', '26yuP'), '뜨거워지다'),
            **dict.fromkeys(('0676C', '06usA'), '선 곳'),
            **dict.fromkeys(('06LFh', '09fv7'), '홀마'),
            **dict.fromkeys(('06x3j', '0685A', '07HCK', '07DL7', '09uJA'), '미스베'),
            **dict.fromkeys(('06q5z', '06rTe'), '기럇 산나'),
            **dict.fromkeys(('06xSK',), '좁다'),
            **dict.fromkeys(('07g33',), '아빅'),
            **dict.fromkeys(('078LK', '074ze', '34BJv'), '날 (칼, 창의)'),
            **dict.fromkeys(('07VMS',), '화문석, 깔개'),
            **dict.fromkeys(('07egd', '07Utw', '07rB8', '07jbf', '137tY', '13NSu', '13KVb'), '브누엘'),
            **dict.fromkeys(('07zFY',), '여델'),
            **dict.fromkeys(('07D2q', '07Kkd', '09Arh', '09nwi', '09BmK', '19APL', '34b5Q', '34Wjz'), '시체, 주검'),
            **dict.fromkeys(('07LPs',), '재주 부리다'),
            **dict.fromkeys(('09fQr',), '번민하게 하다, 격동하다'),
            **dict.fromkeys(('0993D', '096o3', '23DQn'), '어귀'),
            **dict.fromkeys(('09vG4',), '사흘을 지내다'),
            **dict.fromkeys(('09PZ2', '23fop', '26yVq', '39ufm'), '옛날의, 옛적의'),
            **dict.fromkeys(('09p6v', '18PYJ', '18evD', '19JrR'), '새벽'),
            **dict.fromkeys(('10h3K',), '지팡이'),
            **dict.fromkeys(('10J24',), '동작하다'),
            **dict.fromkeys(('104BE', '135Sv'), '뛰다'),
            **dict.fromkeys(('109ZJ',), '암미훌'),
            **dict.fromkeys(('10csG', '11cHm'), '바실래'),
            **dict.fromkeys(('10esS', '199tu'), '당기다'),
            **dict.fromkeys(('11Qzf', '21c7o'), '따뜻하다'),
            **dict.fromkeys(('11fpo', '11uLf'), '시중들다, 봉양하다'),
            **dict.fromkeys(('11DCB', '11tUi', '13Ekx', '13k7w', '13i9m', '13rbK', '13tse'), '예델'),
            **dict.fromkeys(('11ant', '11rnt'), '나누다'),
            **dict.fromkeys(('11zto',), '번갈아 함'),
            **dict.fromkeys(('11kBH', '26v5z', '266qf', '26FKm'), '둘레, 테'),
            **dict.fromkeys(('114Vj',), '빛나다'),
            **dict.fromkeys(('11PTn', '12LLS'), '몰록'),
            **dict.fromkeys(('11784', '11dpR'), '세 번째로 하다'),
            **dict.fromkeys(('11QTX', '198dG'), '가르다'),
            **dict.fromkeys(('12tEh', '12x2S', '12Npq'), '던지다'),
            **dict.fromkeys(('12av1', '12Yp1', '12hkL', '12U11'), '엘리야김'),
            **dict.fromkeys(('13zx5', '13QTj', '19F4h', '33bTo'), '에브라다'),
            **dict.fromkeys(('13gv9', '13xRR'), '에료에내'),
            **dict.fromkeys(('13m6p', '24VSB'), '야사'),
            **dict.fromkeys(('13oTd',), '이대'),
            **dict.fromkeys(('13eV2',), '엘벨렛'),
            **dict.fromkeys(('13rHN', '19WnM', '197JT'), '외치다, 큰 소리를 내다'),
            **dict.fromkeys(('13Qfw', '14VX2', '145gH', '15iqd', '15Ky8', '16min', '16Y5f', '166g8'), '여호하난'),
            **dict.fromkeys(('13kpB', '15CUd'), '엘여호에내'),
            **dict.fromkeys(('14EWC', '19R3X', '23kHb', '252u6', '26BVC', '35SGf'), '끊어지다'),
            **dict.fromkeys(('14YGC',), '태우다'),
            **dict.fromkeys(('14gfA',), '보호하다'),
            **dict.fromkeys(('14g4z',), '쇠사슬, 갈고리'),
            **dict.fromkeys(('15g5s', '16Vy3', '23baG'), '뜯다'),
            **dict.fromkeys(('17awE', '18u6M'), '정하다, 결정하다'),
            **dict.fromkeys(('18Qq3',), '성취'),
            **dict.fromkeys(('187YX',), '구원, 도움'),
            **dict.fromkeys(('18R5N', '18cqT', '19b3m', '20Ekx'), '의뢰, 소망'),
            **dict.fromkeys(('18vnQ', '18E7d'), '교대, 놓임'),
            **dict.fromkeys(('18ngx',), '도량, 크기'),
            **dict.fromkeys(('18zfC', '18cUK'), '방어하는 것, 토성'),
            **dict.fromkeys(('18X3d',), '화목하다'),
            **dict.fromkeys(('18cD3', '1851b', '366By'), '황폐, 황무한 땅'),
            **dict.fromkeys(('187PA',), '잃게 하다'),
            **dict.fromkeys(('18rW3',), '갈고리'),
            **dict.fromkeys(('18MkP', '24j63'), '끓다'),
            **dict.fromkeys(('19gMU',), '찢다'),
            **dict.fromkeys(('19WTF',), '기쁘게 받다'),
            **dict.fromkeys(('19HP6', '19gGY'), '유일한 것'),
            **dict.fromkeys(('19sAH',), '바르다 (기름을)'),
            **dict.fromkeys(('19Dxr', '19NUe'), '외로운, 고독한'),
            **dict.fromkeys(('193ho', '19pVY'), '찌르다, 누르다'),
            **dict.fromkeys(('19KnE', '21ZkJ'), '우매'),
            **dict.fromkeys(('19hWs',), '잉태하다'),
            **dict.fromkeys(('19rif',), '변함'),
            **dict.fromkeys(('19rfv',), '평평하게 하다'),
            **dict.fromkeys(('19Gyr',), '회오리바람'),
            **dict.fromkeys(('19kgg', '24eKy'), '쏘다 (활을)'),
            **dict.fromkeys(('19YUM', '23a34'), '굴러가는 검불'),
            **dict.fromkeys(('19NCi',), '체질'),
            **dict.fromkeys(('19ePz',), '등'),
            **dict.fromkeys(('19bbx',), '헐몬'),
            **dict.fromkeys(('19jkh', '251AP'), '건져 내다'),
            **dict.fromkeys(('19Pkw',), '익히 알다'),
            **dict.fromkeys(('19uDZ',), '던져지다'),
            **dict.fromkeys(('20iee', '26SnS'), '광풍, 폭풍'),
            **dict.fromkeys(('20krV',), '높이다'),
            **dict.fromkeys(('20vcs',), '눈 깜짝일 동안'),
            **dict.fromkeys(('20aQh',), '깊이 들어가다'),
            **dict.fromkeys(('20F3m',), '가락 (물레의)'),
            **dict.fromkeys(('21GMz',), '삼겹의'),
            **dict.fromkeys(('23wNE', '23tNW', '23Rom', '23qcU'), '르말리야'),
            **dict.fromkeys(('23a5r',), '괴롭게 하다'),
            **dict.fromkeys(('23GVi',), '놓음'),
            **dict.fromkeys(('23FQm',), '움키다'),
            **dict.fromkeys(('232Cm',), '손을 댐'),
            **dict.fromkeys(('238MY',), '맡은 자, 청지기'),
            **dict.fromkeys(('23bVo',), '관직'),
            **dict.fromkeys(('23b8z',), '지음을 받은 물건'),
            **dict.fromkeys(('23vxK',), '침, 지나감'),
            **dict.fromkeys(('24min',), '덫, 올무'),
            **dict.fromkeys(('241c2',), '분깃 (헤아린 몫)'),
            **dict.fromkeys(('24kxi',), '기절하다'),
            **dict.fromkeys(('24S39',), '놓다, 잃다'),
            **dict.fromkeys(('24YVs', '24qmc', '24qGa', '24nuN'), '길헤레스'),
            **dict.fromkeys(('24B7b', '24gDT'), '홀연히'),
            **dict.fromkeys(('244Bt', '26KsP'), '멸하는 자'),
            **dict.fromkeys(('26K3s', '26eEz', '26yqG'), '누각, 누'),
            **dict.fromkeys(('26p3z', '26htW', '26AMy', '2661t', '26uCp'), '마광하다, 빛내다'),
            **dict.fromkeys(('26WDo',), '삼층의'),
            **dict.fromkeys(('263FS',), '밑받침'),
            **dict.fromkeys(('27z48',), '놓다'),
            **dict.fromkeys(('27J9s', '27RHd', '27Hyg', '38LRb'), '헬라'),
            **dict.fromkeys(('31zQ2',), '드만'),
            **dict.fromkeys(('35e3z', '35UrG'), '새긴 것'),
            **dict.fromkeys(('393yJ',), '코웃음치다')}


def hebrew_word(el):
    text = ''.join(el.itertext())
    text = TEXT_FIX.get(text, text)
    pieces = text.split('/')
    morph, lemma = OSHB_FIX.get((el.get('morph'), el.get('lemma')), (el.get('morph'), el.get('lemma')))
    assert morph[0] in 'HA', morph
    codes = morph[1:].split('/')
    lemmas = [x.strip() for x in lemma.split('/')]
    segs, glosses, li = [], [], 0
    for i, code in enumerate(codes):
        if code == 'Sp3fs' and i < len(pieces) and strip_marks(pieces[i]).endswith('ךְ'):   # OSHB 오표기 (창 24:17, 24:23)
            code = 'Sp2fs'
        pos, parse = hebrew_morph(code, morph[0] == 'A')
        seg = {'x': pieces[i] if i < len(pieces) else '', 'pos': pos, 'parse': parse}
        if morph[0] == 'A' and code == 'Td' and i > 0:   # 아람어 한정형 어미 -א/-ה: 표제어가 따로 없음
            seg['pos'], seg['ko'] = '정관사 어미', '그'
        elif code[0] == 'S':
            seg['ko'] = SUFFIX_GLOSS.get(code[2:5], '')
            if code[1] == 'p' and seg['ko']:
                glosses.append(seg['ko'])
        else:
            lem = lemmas[li] if li < len(lemmas) else ''
            li += 1
            if lem in H_PREFIX:
                seg['name'], seg['ko'] = H_PREFIX[lem]
                glosses.append(seg['ko'])
            else:
                sid = 'H6211b' if lem == '6211 b' else 'H' + re.match(r'\+?(\d+)', lem).group(1)
                seg['sid'] = sid
                seg['ko'] = lex_entry(sid, LEX_HE)
                hom = re.sub(r'^\+?(\d+) ?([a-z]?)$', r'\1\2', lem)
                seg['ko'] = H_HOM.get(hom, seg['ko'])
                if hom == '2490c' and code[:2] in ('Vh', 'VH'):   # 히필·호팔은 시작하다, 나머지는 더럽히다
                    seg['ko'] = '시작하다, 더럽히다'
                if hom == '3384b' and code[1] == 'q':   # 칼은 쏘다·던지다, 히필은 주로 가르치다
                    seg['ko'] = '쏘다, 던지다'
                seg['ko'] = H_HOM_ID.get(el.get('id'), seg['ko'])
                glosses.append(seg['ko'])
        segs.append(seg)
    plain = text.replace('/', '')
    word = {'t': plain, 'segs': segs, 'gl': ' '.join(g.split(',')[0] for g in glosses if g),
            '_ctx': (pieces, codes, [s.get('sid') for s in segs], morph[0] == 'A')}
    set_pron(word)
    if morph[0] == 'A' and segs[0].get('sid') != 'H3026':
        word['note'] = ARAM_NOTE
    if morph[0] == 'A' and segs[0].get('sid') == 'H3026':
        word['note'] = '아람어입니다. 라반이 쓴 말로, 야곱이 히브리어로 부른 갈르엣과 같은 뜻인 "증거의 무더기"입니다.'
    if any(s.get('sid') == 'H3068' for s in segs):
        word['note'] = '하나님의 이름입니다. 유대 전통은 이 이름을 소리 내지 않고 아도나이(주)로 읽었고, 개역 성경은 여호와로 옮깁니다.'
    if any(s.get('sid') == 'H3069' for s in segs):
        word['note'] = '하나님의 이름입니다. 바로 앞에 아도나이(주)가 있으면 겹치지 않도록 엘로힘으로 읽었고, 개역 성경은 여호와로 옮깁니다.'
    return word


ARAM_NOTE = '아람어입니다. 동사 줄기는 아람어 이름(페알·파엘·하펠 등)으로 적습니다.'

# 카메츠+슈와가 늘 카메츠 하투프(o)인 낱말: 첫 어근 글자의 카메츠를 o로 읽는다
# 스트롱 표제어가 o가 아닌 모음으로 적힌 명사: שֹׁרֶשׁ (스트롱 שֶׁרֶשׁ) → שָׁרְשֵׁי (쇼르셰, 욥 13:27)
TEXT_FIX['בְּ/שְׂפְתוֹתֶ֑י/ךָ'] = 'בְּ/שִׂפְתוֹתֶ֑י/ךָ'   # 시 45:3 쉰에 히렉 대신 슈와가 찍힘 (베시프토테카)
TEXT_FIX['ו֝/רְמִיָּ֗ה'] = 'וּ֝/רְמִיָּ֗ה'   # 잠 12:24 접속사 와우에 슈렉 점이 빠짐 (우레미야)
TEXT_FIX['ו/טוֹבִֽים'] = 'וּ/טוֹבִֽים'   # 잠 15:3 (우토빔)
TEXT_FIX['לִבּ֑/ו'] = 'לִבּ֑/וֹ'   # 전 2:22 접미사 와우에 홀렘이 빠짐 (립보)
TEXT_FIX['כָּרְמִ֥/י'] = 'כַּרְמִ֥/י'   # 아 8:12 카메츠로 적힌 כַּרְמִי (1:6과 같게, 카르미)
TEXT_FIX['קְוּצּוֹתָי/ו֙'] = 'קְוֻּצּוֹתָי/ו֙'   # 아 5:11 와우에 키부츠가 빠짐 (5:2와 같게, 케부초타브)
TEXT_FIX['חַיֶּֽי/ה'] = 'חַיֶּֽי/הָ'   # 잠 31:12 3여단 접미사의 카메츠가 빠짐 (하예하, WLC도 특이 철자로 표시)
TEXT_FIX['מִשְׁל֣וֹח'] = 'מִשְׁל֣וֹחַ'   # 사 11:14 끝 파타가 빠짐 (미쉴로아흐)
TEXT_FIX['סֹחֲרֶ֨י/ה֙'] = 'סֹחֲרֶ֨י/הָ֙'   # 사 23:8 3여단 접미사의 카메츠가 빠짐 (소하레하)
TEXT_FIX['קוָֹֽ/י'] = 'קֹוָֽ/י'   # 사 49:23 홀렘이 자음 와우에 겹쳐 찍힘 (코바이)
TEXT_FIX['בָּ֣מֳותֵי'] = 'בָּ֣מֳתֵי'   # 사 58:14 케티브의 와우가 남음 (14:14와 같게, 보모테)
TEXT_FIX['וְ/נִקְוּ֨וּ'] = 'וְ/נִקְו֨וּ'   # 렘 3:17 자음 와우에 점이 겹쳐 찍힘 (베니크부)
TEXT_FIX['יְכָונְיָ֨ה'] = 'יְכָנְיָ֨ה'   # 렘 27:20 케티브의 와우가 남음 (24:1과 같게, 예콘야)
TEXT_FIX['לְ/קוָֹ֔/ו'] = 'לְ/קֹוָ֔/ו'   # 애 3:25 홀렘이 자음 와우에 겹쳐 찍힘 (레코바브, 사 49:23과 같음)
TEXT_FIX['חכּ֖/וֹ'] = 'חִכּ֖/וֹ'   # 애 4:4 히렉이 빠짐 (히코)
TEXT_FIX['הָיתָ֣ה'] = 'הָיְתָ֣ה'   # 겔 21:12(히브리어 21:17) 슈와가 빠짐 (읽기는 그대로 하이타)
TEXT_FIX['וּ/מֵ/הֳ/עֲזָרָ֨ה'] = 'וּ/מֵ/הָ/עֲזָרָ֨ה'   # 겔 43:14 정관사 카메츠가 하텝 카메츠로 적힘 (우메하아자라)
TEXT_FIX['לֶ/אֱכָול'] = 'לֶ/אֱכָל'   # 겔 44:3 케티브의 와우가 남음 (레에콜)
TEXT_FIX['שַׁוִּ֗יְו'] = 'שַׁוִּ֗יו'   # 단 5:21 שַׁוִּיְו 요드에 남은 슈와 (3:28 שַׁנִּיו 처럼, 샤비브)
TEXT_FIX['שְׁלִ֖יַחַ'] = 'שְׁלִ֖יחַ'   # 단 5:24 숨은 파타가 요드에도 찍힘 (셸리아흐)
TEXT_FIX['אַרְיָותָ֑/א'] = 'אַרְיָוָתָ֑/א'   # 단 6:12 와우에 카메츠가 빠짐 (6:7과 같게, 아르야바타)
TEXT_FIX['מִ/פָּנֶ֔י/ה'] = 'מִ/פָּנֶ֔י/הָ'   # 호 2:2(히브리어 2:4) 3여단 접미사의 카메츠가 빠짐 (미파네하)
TEXT_FIX['וִּ/כְ/י֖וֹם'] = 'וּ/כְ/י֖וֹם'   # 호 2:15(히브리어 2:17) 슈렉 와우에 히렉이 겹쳐 찍힘 (우케욤)
O_LEMMA_SID = {'H8328'}
HATUF_SID = {'H7438', 'H168', 'H6944', 'H2451', 'H5797', 'H2706', 'H3801', 'H4888', 'H4893', 'H7141', 'H7145', 'H2670', 'H6195', 'H70', 'H551', 'H8483', 'H6995', 'H1799', 'H542', 'H6548', 'H8270', 'H6904', 'H591', 'H6467'}
O_MARKS = {pron.HOLAM, pron.HOLAM_H, pron.QATAN, pron.HQAM, pron.QUBUTS}


def lemma_has_o(sid, letters, j):
    """표제어의 같은 자리 글자(j번째)가 o 모음을 가지는가: חֹק, עֹז, קִנָּמוֹן. דֹּדָתְךָ 의 둘째 ד 는 아니다"""
    lem = pron._he_letters(LEX_HE[sid].get('lemma') or '') if sid in LEX_HE else []
    if j < 0 or j >= len(lem) or j >= len(letters) or lem[j]['c'] != letters[j]['c']:
        return False
    return bool(lem[j]['m'] & O_MARKS) or j + 1 < len(lem) and lem[j + 1]['c'] == 'ו' and pron.HOLAM in lem[j + 1]['m']


# 칼 미완료가 a 모음인 동사: 접미사가 붙어도 카메츠가 길다 (יִשְׁאָלְךָ 이쉬알레카, יִירָשְׁךָ 이라셰카, אִיעָצְךָ 이아체카)
A_CLASS_SID = {'H7592', 'H3423', 'H3289', 'H3988', 'H5401'}


def lemma_has_qamets(sid, letters, j):
    """표제어의 같은 자리 글자(j번째)가 카메츠를 가지는가: 아람어 מָרָדְתָּא (표제어 מָרָד)"""
    lem = pron._he_letters(LEX_HE[sid].get('lemma') or '') if sid in LEX_HE else []
    return 0 <= j < len(lem) and j < len(letters) and lem[j]['c'] == letters[j]['c'] and pron.QAMETS in lem[j]['m']


def pron_hints(pieces, codes, sids, maqqef, aram=False):
    """형태 분석으로 카메츠 하투프 등 규칙만으로 정하기 어려운 읽기를 글자 번호별로 정한다."""
    force, start, keep_long = {}, 0, False
    nseg = len(pieces)
    for k, code in enumerate(codes):
        L = pron._he_letters(pieces[k]) if k < nseg else []
        sid = sids[k] if k < len(sids) else None
        qs = [j for j in range(len(L)) if pron.QAMETS in L[j]['m']]
        first_qs = next((j for j in qs if j + 1 < len(L) and pron.SHEVA in L[j + 1]['m']), None)
        if code[0] == 'V' and len(code) > 2:
            stem, conj = code[1], code[2]
            if aram and stem == 'q' and conj in 'cviwhj':                     # 아람어 페알에는 칼 규칙이 맞지 않음: לִמְהָךְ (림하크)
                pass
            elif stem == 'q' and conj == 'c' and first_qs is not None:          # 칼 부정사 연계형: לְשָׁכְנִי (레쇼크니)
                force[start + first_qs] = 'o'
            elif stem == 'q' and conj == 'v' and first_qs is not None:        # 칼 명령형 + 접미사: הָרְגֵנִי (호르게니)
                force[start + first_qs] = 'o'
            elif stem == 'q' and conj == 'v' and qs and qs[0] == 0 and len(L) > 1 and pron.DAGESH in L[1]['m']:
                force[start] = 'o'                                            # 겹자음 동사 명령형: חָנֵּנִי (호네니, 시 4:1)
            elif aram and stem in 'mMPuL' and conj in 'iwhjvcrsp':             # 아람어 줄기 부호는 히브리어와 다름: מִתְעָרְבִין (미트아레빈, 단 2:43)
                if first_qs is not None:
                    force[start + first_qs] = 'a'
            elif stem in 'mM' and first_qs is not None:                       # 포엘 분사: מְלָשְׁנִי (멜로셰니, 시 101:5)
                force[start + first_qs] = 'o'
            elif stem == 'j' and qs and qs[0] == 0:                           # 페알랄: יָפְיָפִיתָ (요프야피타, 시 45:2)
                force[start] = 'o'
            elif stem == 'q' and conj == 'p' and first_qs is not None and lemma_has_o(sid, L, first_qs) and 'ֽ' not in L[first_qs]['m']:
                force[start + first_qs] = 'o'                                 # 표제어가 o인 상태 동사: יְכָלְתִּיו (예콜티브, 시 13:5). 휴지형 שָׁכָֽלְתִּי (샤칼티, 창 43:14)는 길다
            elif stem == 'q' and conj in 'iwhj' and first_qs is not None and k + 1 < len(codes) and codes[k + 1][0] == 'S' \
                    and sid not in A_CLASS_SID:
                force[start + first_qs] = 'o'                                 # 칼 미완료 + 접미사: נֶאֱסָרְךָ (네에소르카, 삿 15:13)
            elif stem in 'HuL' and qs and qs[0] == 0:                          # 호팔 접두 모음: מָשְׁזָר (모쉬자르), 폴팔: כָּלְכְּלוּ (콜켈루, 왕상 20:27)
                j = qs[0]
                force[start + j] = 'o'
                if j + 1 < len(L) and L[j + 1]['c'] in 'אהחע' and pron.QAMETS in L[j + 1]['m']:
                    force[start + j + 1] = 'o'                                # תָעָבְדֵם (토오브뎀)
            elif stem == 'P' and (q := next((j for j in qs if j + 1 < len(L) and pron.DAGESH in L[j + 1]['m']), None)) is not None:
                force[start + q] = 'o'                                        # 푸알 어간 모음이 o: כָרַּת (코라트, 겔 16:4), מְאָדָּמִים (메오다밈, 출 25:5)
            elif (conj in 'pqrs' or stem in 'Npt') and first_qs is not None:  # 분사·완료·니팔·피엘·히트파엘의 긴 카메츠: מְשָׁרְתוֹ, הִמָּכְרוֹ, לְשָׁרְתוֹ
                force[start + first_qs] = 'a'
            if conj == 'p' and code[3:6] == '3fs' and len(L) > 1 and L[-1]['c'] == 'ת' and pron.SHEVA in L[-1]['m'] and pron.QAMETS in L[-2]['m']:
                force[start + len(L) - 1] = '-'                               # 휴지형 3여단 완료 + 접미사: בִּעֲתָתְנִי (비아타트니, 사 21:4)
            if conj in 'pq' and code[3:6] == '1cp' and len(L) > 3 and L[-2]['c'] == 'נ' and pron.SHEVA in L[-3]['m'] and pron.QAMETS in L[-4]['m']:
                force[start + len(L) - 3] = '-'                               # 휴지형 1복 완료: נוֹשָׁעְנוּ (노샤누, 렘 8:20), שֻׁדָּדְנוּ (슈다드누)
            if conj in 'pqrs':
                keep_long = True
        elif code[0] in 'NA' and sid:
            if sid in HATUF_SID and qs and qs[0] == 0:                        # קָדְשֶׁךָ, קָֽדָשִׁים (코다쉼)
                force[start] = 'o'
                if len(L) > 2 and 1 in qs and (pron.DAGESH in L[2]['m'] or sid in ('H168', 'H6467')):   # 겹자음 앞 닫힌 음절도 o: קָטָנִּי (코토니, 왕상 12:10), בְאָהָלְךָ (베오홀카, 시 61:5), פָּעָלְךָ (포올카, 합 3:2)
                    force[start + 1] = 'o'
            elif sid in O_LEMMA_SID and qs and qs[0] == 0:                    # 복수도 o: מִשָּׁרָשָׁיו (미쇼라샤브, 사 11:1)
                force[start] = 'o'
            elif first_qs is not None and (lemma_has_o(sid, L, first_qs) and sid != 'H4070' or sid in O_LEMMA_SID):   # H4070 은 מְדָר 이기도 함: מְדָרְהוֹן (메다레혼, 단 2:11)
                force[start + first_qs] = 'o'                                 # 표제어가 o인 명사: אָבְנַיִם (오브나임)
            elif aram and first_qs is not None and lemma_has_qamets(sid, L, first_qs):
                force[start + first_qs] = 'a'                                 # 아람어 표제어의 긴 카메츠: מָרָדְתָּא (마라드타)
            if k == nseg - 1 and not lemma_has_o(sid, L, len(L) - 2) and not (sid == 'H7227' and maqqef):   # רָב־ 은 명사 רֹב (로브, 욥 23:6)
                keep_long = True                                              # הָעָם־ 은 그대로 (하암)
        elif code[0] == 'D' and sid in HATUF_SID and qs and qs[0] == 0:      # 부사: אָמְנָם (옴남)
            force[start] = 'o'
        if code[0] == 'D' and sid == 'H3119':                                 # 부사 יוֹמָם־ 은 그대로 (요맘, 렘 33:20)
            keep_long = True
        if code[0] == 'R' and code[1:2] == 'd' and k + 1 < nseg:               # 전치사+관사 뒤 요드 슈와: בַּיְאֹר (바예오르)
            nl = pron._he_letters(pieces[k + 1])
            if nl and nl[0]['c'] == 'י' and pron.SHEVA in nl[0]['m']:
                force[start + len(L)] = 'e'
        if k + 1 < nseg and L and pron.QAMETS in L[-1]['m']:                 # 접두사 카메츠 + 하텝 카메츠: בָּאֳהָבִים (바오하빔, 잠 7:18)
            nl = pron._he_letters(pieces[k + 1])
            if nl and pron.HQAM in nl[0]['m']:
                force[start + len(L) - 1] = 'a'
        if code[0] == 'R' and k + 1 < nseg and L and pron.HIRIQ in L[-1]['m']:   # 히렉 전치사 뒤 모음 없는 요드는 묵음, 다음 슈와도 묵음: כִּיתְרוֹן (키트론, 전 2:13)
            nl = pron._he_letters(pieces[k + 1])
            if len(nl) > 1 and nl[0]['c'] == 'י' and not nl[0]['m'] and pron.SHEVA in nl[1]['m']:
                force[start + len(L) + 1] = '-'
        if code[0] == 'T' and code[1:2] == 'r' and k + 1 < nseg:               # 관계사 뒤 다게쉬 빠진 요드 슈와: שֶׁיְשַׁלֶּם (셰예샬렘, 시 137:8)
            nl = pron._he_letters(pieces[k + 1])
            if nl and nl[0]['c'] == 'י' and pron.SHEVA in nl[0]['m'] and pron.DAGESH not in nl[0]['m']:
                force[start + len(L)] = 'e'
        if aram and sid == 'H6925' and qs:                                 # 아람어 קֳדָם־ (코담)
            force[start + qs[-1]] = 'a'
            if qs[0] == 0 and len(qs) > 1:                                  # 하텝 대신 카메츠: קָֽדָמַי (코다마이, 단 2:9)
                force[start + qs[0]] = 'o'
        if aram and sid == 'H6903' and qs and qs[0] == 0:                  # קֳבֵל + 접미사: לְקָבְלָךְ (레코블라크, 단 2:31)
            force[start] = 'o'
        if sid in ('H1095', 'H1096', 'H1112', 'H1113'):                    # 벨드사살·벨사살의 라메드 슈와는 묵음 (벨테샤차르, 벨샤차르)
            force[start + 1] = '-'
        start += len(L)
    if aram:                                                                     # 아람어 하텝 카메츠 앞 카메츠는 길다: לָקֳבֵל (라코벨), אֲבָהֳתַנָא (아바호타나)
        L = pron._he_letters(''.join(pieces))
        for j in range(len(L) - 1):
            if pron.QAMETS in L[j]['m'] and pron.HQAM in L[j + 1]['m']:
                force.setdefault(j, 'a')
    if maqqef and not keep_long:                                                                 # 막켑 앞 닫힌 끝 음절: חָק־ (호크), שְׁמָר־ (셰모르)
        L = pron._he_letters(''.join(pieces))
        n = len(L)
        if n >= 2 and pron.QAMETS in L[n - 2]['m'] and not any(v in L[n - 1]['m'] for v in pron.VOWELS)                 and not (L[n - 1]['c'] in 'אהו' and pron.DAGESH not in L[n - 1]['m']) and force.get(n - 2) != 'a':
            force[n - 2] = 'o'
    return force


def set_pron(word, maqqef=False):
    pieces, codes, sids, aram = word['_ctx']
    plain = ''.join(pieces)
    force = pron_hints(pieces, codes, sids, maqqef, aram)
    toks = pron.hebrew(plain, force=force)
    word['tr'], word['hg'] = pron.to_latin(toks), pron.to_hangul(toks)
    base = pron.hebrew(plain)
    # 읽기가 규칙만의 결과와 다르면 음성 파일도 따로 만든다
    if base != toks:
        word['sp'] = pron.spoken(plain, force)
        word['a'] = pron.audio_name(word['sp'])
    else:
        word.pop('sp', None)
        word['a'] = pron.audio_name(plain)


HEB_ROOTS = {}
OSIS = '{http://www.bibletechnologies.net/2003/OSIS/namespace}'


def to_translation_ref(book, c, v):
    """히브리어 성경의 장:절을 번역본(개역한글·KJV) 번호로 바꾼다."""
    if book == 'Gen':   # 히브리어 32:1이 번역본의 31:55이고 32장은 한 칸씩 당겨진다
        return (31, 55) if (c, v) == (32, 1) else (32, v - 1) if c == 32 else (c, v)
    if book == 'Exod':  # 히브리어 7:26~29가 번역본 8:1~4, 21:37이 22:1이다
        if c == 7 and v >= 26:
            return 8, v - 25
        if c == 21 and v == 37:
            return 22, 1
        return (c, v + 4) if c == 8 else (c, v + 1) if c == 22 else (c, v)
    if book == 'Lev':   # 히브리어 5:20~26이 번역본 6:1~7, 6장은 일곱 칸 밀린다
        if c == 5 and v >= 20:
            return 6, v - 19
        return (c, v + 7) if c == 6 else (c, v)
    if book == 'Num':   # 히브리어 17:1~15가 번역본 16:36~50, 25:19는 26:1 앞부분, 30:1이 29:40이다
        if c == 17:
            return (16, v + 35) if v <= 15 else (17, v - 15)
        if c == 25 and v == 19:
            return 26, 1
        if c == 30:
            return (29, 40) if v == 1 else (30, v - 1)
    if book == 'Deut':  # 히브리어 13:1이 번역본 12:32, 23:1이 22:30, 28:69가 29:1이다
        if c in (13, 23):
            return (c - 1, 32 if c == 13 else 30) if v == 1 else (c, v - 1)
        if c == 28 and v == 69:
            return 29, 1
        if c == 29:
            return 29, v + 1
    if book == '1Sam':  # 히브리어 21:1은 번역본 20:42 뒷부분, 24:1이 23:29이다
        if c in (21, 24):
            return (c - 1, 42 if c == 21 else 29) if v == 1 else (c, v - 1)
    if book == '2Sam' and c == 19:  # 히브리어 19:1이 번역본 18:33이다
        return (18, 33) if v == 1 else (19, v - 1)
    if book == '1Kgs':  # 히브리어 5:1~14가 번역본 4:21~34, 22:44는 22:43 뒷부분이다
        if c == 5:
            return (4, v + 20) if v <= 14 else (5, v - 14)
        if c == 22 and v >= 44:
            return 22, v - 1
    if book == '2Kgs' and c == 12:  # 히브리어 12:1이 번역본 11:21이다
        return (11, 21) if v == 1 else (12, v - 1)
    if book == '1Chr':  # 히브리어 5:27~41이 번역본 6:1~15, 6장은 열다섯 칸 밀린다. 12:5는 12:4 뒷부분이다
        if c == 5 and v >= 27:
            return 6, v - 26
        if c == 6:
            return 6, v + 15
        if c == 12 and v >= 5:
            return 12, v - 1
    if book == '2Chr':  # 히브리어 1:18이 번역본 2:1, 13:23이 번역본 14:1이다
        if (c, v) in ((1, 18), (13, 23)):
            return c + 1, 1
        if c in (2, 14):
            return c, v + 1
    if book == 'Job':   # 히브리어 40:25~32가 번역본 41:1~8, 41:1~26이 41:9~34이다
        if c == 40 and v >= 25:
            return 41, v - 24
        if c == 41:
            return 41, v + 8
    if book == 'Neh':   # 히브리어 3:33~38이 번역본 4:1~6, 10:1이 9:38이다. 번역본 7:68은 WLC에 없다
        if c == 3 and v >= 33:
            return 4, v - 32
        if c == 4:
            return 4, v + 6
        if c == 7 and v >= 68:
            return 7, v + 1
        if c == 10:
            return (9, 38) if v == 1 else (10, v - 1)
    if book == 'Isa':   # 히브리어 8:23이 번역본 9:1이고 9장은 한 칸씩, 64장도 한 칸씩 밀린다 (63:19 뒷부분은 HE_SPLIT)
        if (c, v) == (8, 23):
            return 9, 1
        if c in (9, 64):
            return c, v + 1
    if book == 'Jer':   # 히브리어 8:23이 번역본 9:1이고 9장은 한 칸씩 밀린다
        if (c, v) == (8, 23):
            return 9, 1
        if c == 9:
            return 9, v + 1
    if book == 'Ezek' and c == 21:   # 히브리어 21:1~5가 번역본 20:45~49이고 21장은 다섯 칸 당겨진다
        return (20, v + 44) if v <= 5 else (21, v - 5)
    if book == 'Dan':   # 히브리어(아람어) 3:31~33이 번역본 4:1~3이고 4장은 세 칸 밀린다. 6:1이 번역본 5:31이고 6장은 한 칸 당겨진다
        if c == 3 and v >= 31:
            return 4, v - 30
        if c == 4:
            return 4, v + 3
        if c == 6:
            return (5, 31) if v == 1 else (6, v - 1)
    if book == 'Mal' and c == 3 and v >= 19:   # 히브리어 3:19~24가 번역본 4:1~6이다
        return 4, v - 18
    if book == 'Zech' and c == 2:   # 히브리어 2:1~4가 번역본 1:18~21이고 2장은 네 칸 당겨진다
        return (1, v + 17) if v <= 4 else (2, v - 4)
    if book == 'Nah' and c == 2:   # 히브리어 2:1이 번역본 1:15이고 2장은 한 칸씩 당겨진다
        return (1, 15) if v == 1 else (2, v - 1)
    if book == 'Mic' and c in (4, 5):   # 히브리어 4:14가 번역본 5:1이고 5장은 한 칸씩 밀린다
        if c == 4 and v == 14:
            return (5, 1)
        if c == 5:
            return (5, v + 1)
    if book == 'Jonah' and c == 2:   # 히브리어 2:1이 번역본 1:17이고 2장은 한 칸씩 당겨진다
        return (1, 17) if v == 1 else (2, v - 1)
    if book == 'Joel':   # 히브리어 3:1~5가 번역본 2:28~32이고 4장이 번역본 3장이다
        if c == 3:
            return (2, v + 27)
        if c == 4:
            return (3, v)
    if book == 'Hos':   # 히브리어 2:1~2가 번역본 1:10~11이고 2장은 두 칸 당겨진다. 12:1이 번역본 11:12, 14:1이 13:16이다
        if c == 2:
            return (1, v + 9) if v <= 2 else (2, v - 2)
        if c in (12, 14):
            return (c - 1, 12 if c == 12 else 16) if v == 1 else (c, v - 1)
    if book == 'Song' and c == 7:   # 히브리어 7:1이 번역본 6:13이고 7장은 한 칸씩 당겨진다
        return (6, 13) if v == 1 else (7, v - 1)
    if book == 'Eccl':  # 히브리어 4:17이 번역본 5:1이고 5장은 한 칸씩 밀린다
        if (c, v) == (4, 17):
            return 5, 1
        if c == 5:
            return 5, v + 1
    if book == 'Ps':    # 히브리어는 표제를 1절(51·52·54·60편은 1~2절)로 센다. 번역본에는 절 번호가 없어 1절에 합친다
        t = PS_TITLE.get(c, 0)
        return (c, 1) if v <= t + 1 else (c, v - t)
    return c, v


# 시편 표제가 차지하는 히브리어 절 수 (세 원본의 장별 절 수 차이로 확인)
PS_TITLE = {c: 1 for c in (3, 4, 5, 6, 7, 8, 9, 12, 18, 19, 20, 21, 22, 30, 31, 34, 36, 38, 39, 40, 41, 42, 44, 45, 46, 47, 48, 49,
                           53, 55, 56, 57, 58, 59, 61, 62, 63, 64, 65, 67, 68, 69, 70, 75, 76, 77, 80, 81, 83, 84, 85, 88, 89, 92,
                           102, 108, 140, 142)}
PS_TITLE.update({51: 2, 52: 2, 54: 2, 60: 2})


# 번역본에만 있고 히브리어 원문에 없는 절 (권 번호, 장): 절 목록. 원어 칸은 비워 둔다
NO_ORIGINAL = {(16, 7): [68], (40, 17): [21], (40, 18): [11], (40, 23): [14],   # 마 17:21, 18:11, 23:14는 SBLGNT에 없음
               (41, 7): [16], (41, 9): [44, 46], (41, 11): [26], (41, 15): [28],   # 막 7:16, 9:44·46, 11:26, 15:28도 없음
               (42, 17): [36], (42, 23): [17],   # 눅 17:36, 23:17도 없음
               (43, 5): [4], (43, 7): [53], (43, 8): list(range(1, 12)),   # 요 5:4, 7:53~8:11도 없음
               (44, 8): [37], (44, 15): [34], (44, 24): [7], (44, 28): [29],   # 행 8:37, 15:34, 24:7, 28:29도 없음
               (45, 16): [25, 26, 27]}   # 롬 16:25~27(송영)도 없음 (SBLGNT는 16:24를 본문에 둠)
KO_MISSING = {(45, 16): [24]}   # getBible 개역한글에 롬 16:24가 빠져 있다 (SBLGNT·KJV에는 있음)


# 히브리어 한 절이 번역본 두 절에 걸친 곳: (앞 절에 남는 단어 수, 뒷부분이 가는 번역본 장·절)
HE_SPLIT = {('Isa', 63, 19): (9, (64, 1))}   # לוּא קָרַעְתָּ 부터 번역본 64:1


def parse_hebrew(src, ch):
    if src not in HEB_ROOTS:
        HEB_ROOTS[src] = ET.parse(RAW / src).getroot()
    verses = {}
    for vs in HEB_ROOTS[src].iter(OSIS + 'verse'):
        osis = vs.get('osisID').split('.')
        he_ch, he_v = int(osis[1]), int(osis[2])
        v_ch, v_n = to_translation_ref(osis[0], he_ch, he_v)
        n_head, rest = HE_SPLIT.get((osis[0], he_ch, he_v), (None, None))
        if v_ch != ch and not (rest and rest[0] == ch):
            continue
        words, ketiv = [], None
        for el in vs:
            tag = el.tag.split('}')[1]
            if tag == 'seg' and words and el.get('type') == 'x-maqqef' and el.get('subType') != 'x-ketiv':
                words[-1]['t'] += el.text
                set_pron(words[-1], maqqef=True)
            elif tag == 'w' and el.get('type') == 'x-ketiv':
                ketiv = ''.join(el.itertext()).replace('/', '')   # 기록된 글자. 읽는 형태(케레)를 본문에 쓴다
            elif tag == 'w':
                words.append(hebrew_word(el))
            elif tag == 'note' and el.get('type') == 'variant':
                if ketiv:
                    ketiv = el.find(OSIS + 'catchWord').text.replace('/', '')   # 두 단어로 나뉜 케티브도 다 담는다
                qere = [hebrew_word(w) for w in el.iter(OSIS + 'w')]
                words += qere
                old = words[-1].get('note')
                if not qere:
                    note = f'이 단어 뒤에 기록된 글자(케티브) {ketiv}는 읽지 않으므로 본문에 넣지 않았습니다.'
                    words[-1]['note'] = f'{old} {note}' if old else note
                else:
                    note = f'기록된 글자(케티브)는 {ketiv}이고, 본문에는 읽는 형태(케레)를 보여 줍니다.' if ketiv else '기록된 글자(케티브)에는 없고 읽을 때(케레)만 넣는 단어입니다.'
                    words[-1]['note'] = '아람어입니다. ' + note if old == ARAM_NOTE else note
                ketiv = None
        if rest and rest[0] == ch:
            words, v_n = words[n_head:], rest[1]
            words[0]['note'] = f'히브리어 성경에서는 {he_ch}:{he_v}절 뒷부분입니다. 번역본과 절 번호가 다릅니다.'
        elif rest:
            words = words[:n_head]
        elif (v_ch, v_n) != (he_ch, he_v):
            words[0]['note'] = f'히브리어 성경에서는 {he_ch}:{he_v}절입니다. 번역본과 절 번호가 다릅니다.'
        for w in words:
            w.pop('_ctx', None)
        if osis[0] == 'Ps' and he_v <= PS_TITLE.get(he_ch, 0):
            words[0]['note'] = f'시의 표제입니다. 히브리어 성경은 표제를 {he_ch}:{he_v}절로 세고, 번역본은 절 번호 없이 앞에 둡니다.'
        elif osis[0] == 'Ps' and v_n in verses:
            words[0]['note'] = f'여기부터 1절 본문입니다. 히브리어 성경에서는 {he_ch}:{he_v}절입니다.'
        elif v_n in verses:   # 민수기 26:1은 히브리어 25:19와 26:1을 합친다
            words[0]['note'] = f'여기부터 히브리어 성경 {he_ch}:{he_v}절입니다. 앞부분은 히브리어 성경에서 앞 절입니다.'
        verses.setdefault(v_n, []).extend(words)
    return verses


# ---------- 그리스어 형태 코드 ----------
G_POS = {'A-': '형용사', 'C-': '접속사', 'D-': '부사', 'I-': '감탄사', 'N-': '명사', 'P-': '전치사', 'RA': '정관사',
         'RD': '지시대명사', 'RI': '의문·부정대명사', 'RP': '인칭대명사', 'RR': '관계대명사', 'V-': '동사', 'X-': '불변화사'}
G_PER = {'1': '1인칭', '2': '2인칭', '3': '3인칭'}
G_TENSE = {'P': '현재', 'I': '미완료', 'F': '미래', 'A': '부정과거', 'X': '현재완료', 'Y': '과거완료'}
G_VOICE = {'A': '능동태', 'M': '중간태', 'P': '수동태'}
G_MOOD = {'I': '직설법', 'D': '명령법', 'S': '가정법', 'O': '희구법', 'N': '부정사', 'P': '분사'}
G_CASE = {'N': '주격', 'G': '속격', 'D': '여격', 'A': '대격', 'V': '호격'}
G_NUM = {'S': '단수', 'P': '복수'}
G_GEN = {'M': '남성', 'F': '여성', 'N': '중성'}
G_DEG = {'C': '비교급', 'S': '최상급'}
G_MAPS = [G_PER, G_TENSE, G_VOICE, G_MOOD, G_CASE, G_NUM, G_GEN, G_DEG]


def nokey(t):
    return ''.join(c for c in ud.normalize('NFD', t) if ud.category(c) != 'Mn').lower()


GR_EXACT, GR_LOOSE = {}, {}
for sid, e in LEX_GR.items():
    lem = ud.normalize('NFC', e.get('lemma', ''))
    GR_EXACT.setdefault(lem, sid)
    GR_LOOSE.setdefault(nokey(lem), sid)
# MorphGNT 표제어와 스트롱 사전 표기가 다른 경우
GR_FIX = json.loads((HERE / 'greek_lemma_fix.json').read_text(encoding='utf-8')) if (HERE / 'greek_lemma_fix.json').exists() else {}
unmatched = {}


def parse_greek(src, ch):
    verses = {}
    for line in (RAW / src).read_text(encoding='utf-8').splitlines():
        ref, pos, code, punct, _word, _norm, lemma = line.split(' ')
        if int(ref[2:4]) != ch:
            continue
        lemma = ud.normalize('NFC', lemma)
        if _word == 'ζηνᾶν':   # MorphGNT가 딛 3:13 이름 Ζηνᾶν(세나)의 첫 글자를 소문자로 적음 (SBLGNT는 대문자)
            punct, _word = punct.replace('ζ', 'Ζ'), 'Ζηνᾶν'
        if _word == 'ἀναθήμασιν':   # MorphGNT가 눅 21:5의 ἀνάθημα(헌물)를 ἀνάθεμα(저주)로 적음
            lemma = 'ἀνάθημα'
        if lemma == 'δέω':   # MorphGNT는 δεῖ(해야 하다)와 δέομαι(간청하다)의 표제어도 δέω(매다)로 적음
            if nokey(_norm) in ('δει', 'εδει', 'δεον', 'δεοντα', 'δειν', 'δεη'):
                lemma = 'δεῖ'
            elif re.match('δεομ|ε?δεηθ|εδειτο', nokey(_norm)):
                lemma = 'δέομαι'
        if lemma == 'ὁράω' and nokey(_norm) in ('ειδως', 'ειδοτας'):   # MorphGNT는 εἰδώς(알다)와 벧후 1:12 εἰδότας의 표제어를 ὁράω(보다)로 적음
            lemma = 'οἶδα'
        if lemma == 'ἱερός' and nokey(_norm) != 'ιερα' and ref[:4] + src != '0216Mk.txt':   # 명사 τὸ ἱερόν(성전)은 스트롱 번호가 따로 있음 (G2411)
            lemma = 'ἱερόν'
        sid = GR_FIX.get(lemma) or GR_EXACT.get(lemma) or GR_LOOSE.get(nokey(lemma))
        if lemma == 'μήν':   # 스트롱은 불변화사(히 6:14 εἰ μήν, 참으로) G3375와 명사(달) G3376의 표제어가 같음
            sid = 'G3375' if pos == 'X-' else 'G3376'
        ko = ''
        if sid:
            ko = lex_entry(sid, LEX_GR)
            if lemma == 'Ἰησοῦς' and (src, ref[2:]) in (('Ac.txt', '0745'), ('Heb.txt', '0408')):   # 이 두 곳의 Ἰησοῦς는 여호수아
                ko = '여호수아'
            if lemma == 'Πύρρος':   # 행 20:4의 이름. 스트롱 번호는 형용사 πυρρός(붉은)와 같음
                ko = '부로'
        elif lemma == 'ἄμωμον':   # 계 18:13. 스트롱 사전에 없는 낱말
            ko = '향료'
        else:
            unmatched[lemma] = 1
        parse = [m[c] for m, c in zip(G_MAPS, code) if c in m]
        toks = pron.greek(_word)
        verses.setdefault(int(ref[4:]), []).append({
            't': re.sub(r'[⸀-⹿]\d?', '', punct), 'segs': [{'x': _word, 'pos': G_POS[pos], 'parse': parse, 'sid': sid, 'lemma': lemma, 'ko': ko}],
            'tr': pron.to_latin(toks), 'hg': pron.to_hangul(toks, greek=True), 'gl': ko.split(',')[0]})
        if gr_audio.audio_name(_word):
            verses[int(ref[4:])][-1]['a'] = gr_audio.audio_name(_word)
    if src == 'Ac.txt' and ch == 19:   # SBLGNT 행 19:40 끝 문장(καὶ ταῦτα εἰπὼν …)이 번역본의 19:41
        verses[40], verses[41] = verses[40][:-6], verses[40][-6:]
    if src == '2Co.txt' and ch == 10:   # SBLGNT 고후 10:4 끝 두 단어(λογισμοὺς καθαιροῦντες)가 번역본의 5절 첫머리
        verses[4], verses[5] = verses[4][:-2], verses[4][-2:] + verses[5]
    if src == '2Co.txt' and ch == 13:   # SBLGNT 고후 13:12 앞 문장(ἀσπάσασθε … φιλήματι.)이 개역한글에서는 11절 끝
        verses[11], verses[12] = verses[11] + verses[12][:5], verses[12][5:]
    if src == 'Gal.txt' and ch == 2:   # SBLGNT 갈 2:19 끝 두 단어(Χριστῷ συνεσταύρωμαι)가 번역본의 20절 첫머리
        verses[19], verses[20] = verses[19][:-2], verses[19][-2:] + verses[20]
    if src == 'Eph.txt' and ch == 2:   # SBLGNT 엡 2:14 끝 여섯 단어(τὴν ἔχθραν ἐν τῇ σαρκὶ αὐτοῦ)가 번역본의 15절 첫머리
        verses[14], verses[15] = verses[14][:-6], verses[14][-6:] + verses[15]
    if src == 'Eph.txt' and ch == 5:   # SBLGNT 엡 5:14 앞 문장(πᾶν γὰρ … φῶς ἐστιν.)이 번역본의 13절 끝
        verses[13], verses[14] = verses[13] + verses[14][:6], verses[14][6:]
    if src == 'Php.txt' and ch == 2:   # SBLGNT 빌 2:7 끝 다섯 단어(καὶ σχήματι εὑρεθεὶς ὡς ἄνθρωπος)가 번역본의 8절 첫머리
        verses[7], verses[8] = verses[7][:-5], verses[7][-5:] + verses[8]
    if src == '1Th.txt' and ch == 1:   # SBLGNT 살전 1:2 끝 단어(ἀδιαλείπτως)가 번역본의 3절 첫머리
        verses[2], verses[3] = verses[2][:-1], verses[2][-1:] + verses[3]
    if src == '1Th.txt' and ch == 2:   # SBLGNT 살전 2:7 앞 일곱 단어(δυνάμενοι … ἀπόστολοι·)는 번역본의 6절, 2:12 앞 여섯 단어(παρακαλοῦντες … μαρτυρόμενοι,)는 11절 끝
        verses[6], verses[7] = verses[6] + verses[7][:7], verses[7][7:]
        verses[11], verses[12] = verses[11] + verses[12][:6], verses[12][6:]
    if src == 'Heb.txt' and ch == 3:   # SBLGNT 히 3:10 앞 두 단어(τεσσεράκοντα ἔτη·)가 번역본의 9절 끝
        verses[9], verses[10] = verses[9] + verses[10][:2], verses[10][2:]
    if src == 'Heb.txt' and ch == 7:   # SBLGNT 히 7:20 끝 여덟 단어(οἱ μὲν γὰρ … γεγονότες,)가 번역본의 21절 첫머리
        verses[20], verses[21] = verses[20][:-8], verses[20][-8:] + verses[21]
    if src == 'Heb.txt' and ch == 12:   # SBLGNT 히 12:22 끝 단어(πανηγύρει)가 번역본의 23절 첫머리
        verses[22], verses[23] = verses[22][:-1], verses[22][-1:] + verses[23]
    if src == '1Pe.txt' and ch == 3:   # SBLGNT 벧전 3:16 앞 다섯 단어(ἀλλὰ μετὰ πραΰτητος καὶ φόβου,)가 번역본의 15절 끝
        verses[15], verses[16] = verses[15] + verses[16][:5], verses[16][5:]
    if src == 'Rev.txt' and ch == 12:   # SBLGNT 계 12:18(καὶ ἐστάθη … τῆς θαλάσσης.)이 개역한글의 17절 끝 (KJV는 13:1 첫머리)
        verses[17] += verses.pop(18)
    if src == 'Rev.txt' and ch == 2:   # SBLGNT 계 2:28 앞 일곱 단어(ὡς κἀγὼ … τοῦ πατρός μου,)가 번역본의 27절 끝
        verses[27], verses[28] = verses[27] + verses[28][:7], verses[28][7:]
    if src == 'Rev.txt' and ch == 17:   # SBLGNT 계 17:9 끝 네 단어(καὶ βασιλεῖς ἑπτά εἰσιν·)가 번역본의 10절 첫머리
        verses[9], verses[10] = verses[9][:-4], verses[9][-4:] + verses[10]
    if src == '1Jn.txt' and ch == 5:   # SBLGNT 요일 5:6 끝 열두 단어(καὶ τὸ πνεῦμά … ἡ ἀλήθεια.)가 개역한글의 7절, 5:7 전체(ὅτι τρεῖς εἰσιν οἱ μαρτυροῦντες,)가 8절 첫머리
        verses[6], verses[7], verses[8] = verses[6][:-12], verses[6][-12:], verses[7] + verses[8]
    return verses


# 개역한글이 앞 절과 합쳐 옮긴 절 (사 7:8~9, 30:1~2, 48:1~2, 렘 21:1~2, 겔 24:4~5)
KO_MERGED = {(23, 7): 9, (23, 30): 2, (23, 48): 2, (24, 21): 2, (26, 24): 5, (44, 15): 26, (45, 9): 2}   # getBible 개역한글은 행 15:26을 25절에, 롬 9:2를 1절에 합쳐 둠

# getBible 개역한글이 대한성서공회본과 낱말이 다른 곳 [권, 장, 절, 원래 글자, 고칠 글자] (맞춤법 차이는 제외. 침례→세례는 side_text에서 한꺼번에 바꿈)
KO_FIX = json.loads((Path(__file__).parent / 'ko_fix.json').read_text(encoding='utf-8'))


def side_text(name, book, ch):
    d = json.loads((RAW / f'{name}-{book}-{ch}.json').read_text(encoding='utf-8'))
    out = {v['verse']: v['text'].strip() for v in d['verses']}
    if (name, book, ch) == ('korean', 19, 72) and 20 not in out:   # 개역한글 시편 72:20이 19절에 붙어 있다
        out[19], out[20] = (x.strip() for x in out[19].split('이새의 아들', 1))
        out[20] = '이새의 아들 ' + out[20]
    if (name, book, ch) == ('kjv', 64, 1) and 15 not in out:   # KJV 요한삼서 14절 뒷부분이 개역한글·SBLGNT의 15절이다
        out[14], rest = out[14].split(' Peace be to thee.')
        out[15] = '(KJV 14절 뒷부분) Peace be to thee.' + rest
    if name == 'korean' and (book, ch) in KO_MERGED:
        out[KO_MERGED[book, ch]] = f'({KO_MERGED[book, ch] - 1}절과 합쳐 번역됨)'
    for n in NO_ORIGINAL.get((book, ch), []) + KO_MISSING.get((book, ch), []):   # getBible 개역한글에 마 18:11, 막 9:44·46, 11:26, 15:28이 빠져 있다 (SBLGNT에도 없는 절)
        if name == 'korean' and book >= 40 and n not in out:
            out[n] = '(내려받은 개역한글 본문에 이 절이 없음)'
    if (name, book, ch) == ('korean', 22, 6) and not out[13].startswith('돌아오고'):   # getBible 개역한글 아가 6:13은 앞 절반이 빠져 있다 (대한성서공회본은 6:13~14로 나눔)
        out[13] = '돌아오고 돌아오라 술람미 여자야 돌아오고 돌아오라 우리로 너를 보게 하라 ' + out[13]
    if (name, book, ch) == ('korean', 48, 1):   # getBible 개역한글은 갈 1:10의 한 구절이 11절에 들어가 있다 (대한성서공회본으로 확인)
        moved = '사람들에게 좋게 하랴 하나님께 좋게 하랴 '
        assert moved in out[11]
        out[10], out[11] = out[10].replace('이제 내가 ', '이제 내가 ' + moved), out[11].replace(moved, '')
    if (name, book, ch) == ('korean', 44, 20):   # getBible 개역한글 행 20:4 '두기오'는 대한성서공회본에서 '두기고'
        out[4] = out[4].replace('두기오', '두기고')
    if (name, book, ch) == ('korean', 49, 2):   # getBible 개역한글 엡 2:5가 대한성서공회본(그리스도와 함께)과 다름
        assert '그리스도 예수 안에서 살리셨고' in out[5]
        out[5] = out[5].replace('그리스도 예수 안에서 살리셨고', '그리스도와 함께 살리셨고')
    if (name, book, ch) == ('kjv', 47, 13):   # KJV는 고후 13장이 14절. 개역한글 번호(축도가 13절)에 맞추고 KJV 번호를 적어 둔다
        out[11] += ' (KJV 12절) ' + out[12]
        out[12], out[13] = '(KJV 13절) ' + out[13], '(KJV 14절) ' + out.pop(14)
    if name == 'korean':
        for b, c, v, old, new in KO_FIX:
            if (b, c) == (book, ch):
                assert out[v].count(old) == 1, (b, c, v, old)
                out[v] = ' '.join(out[v].replace(old, new).split())
        out = {v: t.replace('침례', '세례') for v, t in out.items()}   # 공회본은 모두 세례
    return out


PARTS = [
    {'file': 'gen-01-11', 'title': '창세기 1~11장', 'name': '창세기', 'book': 1, 'lang': 'he', 'chs': range(1, 12), 'parse': parse_hebrew, 'src': 'Gen.xml'},
    {'file': 'gen-12-25', 'title': '창세기 12~25장', 'name': '창세기', 'book': 1, 'lang': 'he', 'chs': range(12, 26), 'parse': parse_hebrew, 'src': 'Gen.xml'},
    {'file': 'gen-26-50', 'title': '창세기 26~50장', 'name': '창세기', 'book': 1, 'lang': 'he', 'chs': range(26, 51), 'parse': parse_hebrew, 'src': 'Gen.xml'},
    {'file': 'exo-01-18', 'title': '출애굽기 1~18장', 'name': '출애굽기', 'book': 2, 'lang': 'he', 'chs': range(1, 19), 'parse': parse_hebrew, 'src': 'Exod.xml'},
    {'file': 'exo-19-40', 'title': '출애굽기 19~40장', 'name': '출애굽기', 'book': 2, 'lang': 'he', 'chs': range(19, 41), 'parse': parse_hebrew, 'src': 'Exod.xml'},
    {'file': 'lev-01-27', 'title': '레위기 1~27장', 'name': '레위기', 'book': 3, 'lang': 'he', 'chs': range(1, 28), 'parse': parse_hebrew, 'src': 'Lev.xml'},
    {'file': 'num-01-19', 'title': '민수기 1~19장', 'name': '민수기', 'book': 4, 'lang': 'he', 'chs': range(1, 20), 'parse': parse_hebrew, 'src': 'Num.xml'},
    {'file': 'num-20-36', 'title': '민수기 20~36장', 'name': '민수기', 'book': 4, 'lang': 'he', 'chs': range(20, 37), 'parse': parse_hebrew, 'src': 'Num.xml'},
    {'file': 'deu-01-11', 'title': '신명기 1~11장', 'name': '신명기', 'book': 5, 'lang': 'he', 'chs': range(1, 12), 'parse': parse_hebrew, 'src': 'Deut.xml'},
    {'file': 'deu-12-34', 'title': '신명기 12~34장', 'name': '신명기', 'book': 5, 'lang': 'he', 'chs': range(12, 35), 'parse': parse_hebrew, 'src': 'Deut.xml'},
    {'file': 'jos-01-24', 'title': '여호수아 1~24장', 'name': '여호수아', 'book': 6, 'lang': 'he', 'chs': range(1, 25), 'parse': parse_hebrew, 'src': 'Josh.xml'},
    {'file': 'jdg-01-21', 'title': '사사기 1~21장', 'name': '사사기', 'book': 7, 'lang': 'he', 'chs': range(1, 22), 'parse': parse_hebrew, 'src': 'Judg.xml'},
    {'file': 'rut-01-04', 'title': '룻기 1~4장', 'name': '룻기', 'book': 8, 'lang': 'he', 'chs': range(1, 5), 'parse': parse_hebrew, 'src': 'Ruth.xml'},
    {'file': '1sa-01-15', 'title': '사무엘상 1~15장', 'name': '사무엘상', 'book': 9, 'lang': 'he', 'chs': range(1, 16), 'parse': parse_hebrew, 'src': '1Sam.xml'},
    {'file': '1sa-16-31', 'title': '사무엘상 16~31장', 'name': '사무엘상', 'book': 9, 'lang': 'he', 'chs': range(16, 32), 'parse': parse_hebrew, 'src': '1Sam.xml'},
    {'file': '2sa-01-12', 'title': '사무엘하 1~12장', 'name': '사무엘하', 'book': 10, 'lang': 'he', 'chs': range(1, 13), 'parse': parse_hebrew, 'src': '2Sam.xml'},
    {'file': '2sa-13-24', 'title': '사무엘하 13~24장', 'name': '사무엘하', 'book': 10, 'lang': 'he', 'chs': range(13, 25), 'parse': parse_hebrew, 'src': '2Sam.xml'},
    {'file': '1ki-01-11', 'title': '열왕기상 1~11장', 'name': '열왕기상', 'book': 11, 'lang': 'he', 'chs': range(1, 12), 'parse': parse_hebrew, 'src': '1Kgs.xml'},
    {'file': '1ki-12-22', 'title': '열왕기상 12~22장', 'name': '열왕기상', 'book': 11, 'lang': 'he', 'chs': range(12, 23), 'parse': parse_hebrew, 'src': '1Kgs.xml'},
    {'file': '2ki-01-13', 'title': '열왕기하 1~13장', 'name': '열왕기하', 'book': 12, 'lang': 'he', 'chs': range(1, 14), 'parse': parse_hebrew, 'src': '2Kgs.xml'},
    {'file': '2ki-14-25', 'title': '열왕기하 14~25장', 'name': '열왕기하', 'book': 12, 'lang': 'he', 'chs': range(14, 26), 'parse': parse_hebrew, 'src': '2Kgs.xml'},
    {'file': '1ch-01-09', 'title': '역대상 1~9장', 'name': '역대상', 'book': 13, 'lang': 'he', 'chs': range(1, 10), 'parse': parse_hebrew, 'src': '1Chr.xml'},
    {'file': '1ch-10-29', 'title': '역대상 10~29장', 'name': '역대상', 'book': 13, 'lang': 'he', 'chs': range(10, 30), 'parse': parse_hebrew, 'src': '1Chr.xml'},
    {'file': '2ch-01-09', 'title': '역대하 1~9장', 'name': '역대하', 'book': 14, 'lang': 'he', 'chs': range(1, 10), 'parse': parse_hebrew, 'src': '2Chr.xml'},
    {'file': '2ch-10-36', 'title': '역대하 10~36장', 'name': '역대하', 'book': 14, 'lang': 'he', 'chs': range(10, 37), 'parse': parse_hebrew, 'src': '2Chr.xml'},
    {'file': 'ezr-01-10', 'title': '에스라 1~10장', 'name': '에스라', 'book': 15, 'lang': 'he', 'chs': range(1, 11), 'parse': parse_hebrew, 'src': 'Ezra.xml'},
    {'file': 'neh-01-13', 'title': '느헤미야 1~13장', 'name': '느헤미야', 'book': 16, 'lang': 'he', 'chs': range(1, 14), 'parse': parse_hebrew, 'src': 'Neh.xml'},
    {'file': 'est-01-10', 'title': '에스더 1~10장', 'name': '에스더', 'book': 17, 'lang': 'he', 'chs': range(1, 11), 'parse': parse_hebrew, 'src': 'Esth.xml'},
    {'file': 'job-01-21', 'title': '욥기 1~21장', 'name': '욥기', 'book': 18, 'lang': 'he', 'chs': range(1, 22), 'parse': parse_hebrew, 'src': 'Job.xml'},
    {'file': 'job-22-42', 'title': '욥기 22~42장', 'name': '욥기', 'book': 18, 'lang': 'he', 'chs': range(22, 43), 'parse': parse_hebrew, 'src': 'Job.xml'},
    {'file': 'psa-001-041', 'title': '시편 1~41편', 'name': '시편', 'book': 19, 'lang': 'he', 'chs': range(1, 42), 'parse': parse_hebrew, 'src': 'Ps.xml', 'unit': '편'},
    {'file': 'psa-042-072', 'title': '시편 42~72편', 'name': '시편', 'book': 19, 'lang': 'he', 'chs': range(42, 73), 'parse': parse_hebrew, 'src': 'Ps.xml', 'unit': '편'},
    {'file': 'psa-073-089', 'title': '시편 73~89편', 'name': '시편', 'book': 19, 'lang': 'he', 'chs': range(73, 90), 'parse': parse_hebrew, 'src': 'Ps.xml', 'unit': '편'},
    {'file': 'psa-090-106', 'title': '시편 90~106편', 'name': '시편', 'book': 19, 'lang': 'he', 'chs': range(90, 107), 'parse': parse_hebrew, 'src': 'Ps.xml', 'unit': '편'},
    {'file': 'psa-107-150', 'title': '시편 107~150편', 'name': '시편', 'book': 19, 'lang': 'he', 'chs': range(107, 151), 'parse': parse_hebrew, 'src': 'Ps.xml', 'unit': '편'},
    {'file': 'pro-01-31', 'title': '잠언 1~31장', 'name': '잠언', 'book': 20, 'lang': 'he', 'chs': range(1, 32), 'parse': parse_hebrew, 'src': 'Prov.xml'},
    {'file': 'ecc-01-12', 'title': '전도서 1~12장', 'name': '전도서', 'book': 21, 'lang': 'he', 'chs': range(1, 13), 'parse': parse_hebrew, 'src': 'Eccl.xml'},
    {'file': 'sng-01-08', 'title': '아가 1~8장', 'name': '아가', 'book': 22, 'lang': 'he', 'chs': range(1, 9), 'parse': parse_hebrew, 'src': 'Song.xml'},
    {'file': 'isa-01-39', 'title': '이사야 1~39장', 'name': '이사야', 'book': 23, 'lang': 'he', 'chs': range(1, 40), 'parse': parse_hebrew, 'src': 'Isa.xml'},
    {'file': 'isa-40-66', 'title': '이사야 40~66장', 'name': '이사야', 'book': 23, 'lang': 'he', 'chs': range(40, 67), 'parse': parse_hebrew, 'src': 'Isa.xml'},
    {'file': 'jer-01-25', 'title': '예레미야 1~25장', 'name': '예레미야', 'book': 24, 'lang': 'he', 'chs': range(1, 26), 'parse': parse_hebrew, 'src': 'Jer.xml'},
    {'file': 'jer-26-52', 'title': '예레미야 26~52장', 'name': '예레미야', 'book': 24, 'lang': 'he', 'chs': range(26, 53), 'parse': parse_hebrew, 'src': 'Jer.xml'},
    {'file': 'lam-01-05', 'title': '예레미야애가 1~5장', 'name': '예레미야애가', 'book': 25, 'lang': 'he', 'chs': range(1, 6), 'parse': parse_hebrew, 'src': 'Lam.xml'},
    {'file': 'ezk-01-24', 'title': '에스겔 1~24장', 'name': '에스겔', 'book': 26, 'lang': 'he', 'chs': range(1, 25), 'parse': parse_hebrew, 'src': 'Ezek.xml'},
    {'file': 'ezk-25-48', 'title': '에스겔 25~48장', 'name': '에스겔', 'book': 26, 'lang': 'he', 'chs': range(25, 49), 'parse': parse_hebrew, 'src': 'Ezek.xml'},
    {'file': 'dan-01-12', 'title': '다니엘 1~12장', 'name': '다니엘', 'book': 27, 'lang': 'he', 'chs': range(1, 13), 'parse': parse_hebrew, 'src': 'Dan.xml'},
    {'file': 'hos-01-14', 'title': '호세아 1~14장', 'name': '호세아', 'book': 28, 'lang': 'he', 'chs': range(1, 15), 'parse': parse_hebrew, 'src': 'Hos.xml'},
    {'file': 'jol-01-03', 'title': '요엘 1~3장', 'name': '요엘', 'book': 29, 'lang': 'he', 'chs': range(1, 4), 'parse': parse_hebrew, 'src': 'Joel.xml'},
    {'file': 'amo-01-09', 'title': '아모스 1~9장', 'name': '아모스', 'book': 30, 'lang': 'he', 'chs': range(1, 10), 'parse': parse_hebrew, 'src': 'Amos.xml'},
    {'file': 'oba-01', 'title': '오바댜 1장', 'name': '오바댜', 'book': 31, 'lang': 'he', 'chs': range(1, 2), 'parse': parse_hebrew, 'src': 'Obad.xml'},
    {'file': 'jon-01-04', 'title': '요나 1~4장', 'name': '요나', 'book': 32, 'lang': 'he', 'chs': range(1, 5), 'parse': parse_hebrew, 'src': 'Jonah.xml'},
    {'file': 'mic-01-07', 'title': '미가 1~7장', 'name': '미가', 'book': 33, 'lang': 'he', 'chs': range(1, 8), 'parse': parse_hebrew, 'src': 'Mic.xml'},
    {'file': 'nam-01-03', 'title': '나훔 1~3장', 'name': '나훔', 'book': 34, 'lang': 'he', 'chs': range(1, 4), 'parse': parse_hebrew, 'src': 'Nah.xml'},
    {'file': 'hab-01-03', 'title': '하박국 1~3장', 'name': '하박국', 'book': 35, 'lang': 'he', 'chs': range(1, 4), 'parse': parse_hebrew, 'src': 'Hab.xml'},
    {'file': 'zep-01-03', 'title': '스바냐 1~3장', 'name': '스바냐', 'book': 36, 'lang': 'he', 'chs': range(1, 4), 'parse': parse_hebrew, 'src': 'Zeph.xml'},
    {'file': 'hag-01-02', 'title': '학개 1~2장', 'name': '학개', 'book': 37, 'lang': 'he', 'chs': range(1, 3), 'parse': parse_hebrew, 'src': 'Hag.xml'},
    {'file': 'zec-01-14', 'title': '스가랴 1~14장', 'name': '스가랴', 'book': 38, 'lang': 'he', 'chs': range(1, 15), 'parse': parse_hebrew, 'src': 'Zech.xml'},
    {'file': 'mal-01-04', 'title': '말라기 1~4장', 'name': '말라기', 'book': 39, 'lang': 'he', 'chs': range(1, 5), 'parse': parse_hebrew, 'src': 'Mal.xml'},
    {'file': 'mat-01-14', 'title': '마태복음 1~14장', 'name': '마태복음', 'book': 40, 'lang': 'gr', 'chs': range(1, 15), 'parse': parse_greek, 'src': 'Mt.txt'},
    {'file': 'mat-15-28', 'title': '마태복음 15~28장', 'name': '마태복음', 'book': 40, 'lang': 'gr', 'chs': range(15, 29), 'parse': parse_greek, 'src': 'Mt.txt'},
    {'file': 'mrk-01-16', 'title': '마가복음 1~16장', 'name': '마가복음', 'book': 41, 'lang': 'gr', 'chs': range(1, 17), 'parse': parse_greek, 'src': 'Mk.txt'},
    {'file': 'luk-01-12', 'title': '누가복음 1~12장', 'name': '누가복음', 'book': 42, 'lang': 'gr', 'chs': range(1, 13), 'parse': parse_greek, 'src': 'Lk.txt'},
    {'file': 'luk-13-24', 'title': '누가복음 13~24장', 'name': '누가복음', 'book': 42, 'lang': 'gr', 'chs': range(13, 25), 'parse': parse_greek, 'src': 'Lk.txt'},
    {'file': 'jhn-01-12', 'title': '요한복음 1~12장', 'name': '요한복음', 'book': 43, 'lang': 'gr', 'chs': range(1, 13), 'parse': parse_greek, 'src': 'Jn.txt'},
    {'file': 'jhn-13-21', 'title': '요한복음 13~21장', 'name': '요한복음', 'book': 43, 'lang': 'gr', 'chs': range(13, 22), 'parse': parse_greek, 'src': 'Jn.txt'},
    {'file': 'act-01-14', 'title': '사도행전 1~14장', 'name': '사도행전', 'book': 44, 'lang': 'gr', 'chs': range(1, 15), 'parse': parse_greek, 'src': 'Ac.txt'},
    {'file': 'act-15-28', 'title': '사도행전 15~28장', 'name': '사도행전', 'book': 44, 'lang': 'gr', 'chs': range(15, 29), 'parse': parse_greek, 'src': 'Ac.txt'},
    {'file': 'rom-01-16', 'title': '로마서 1~16장', 'name': '로마서', 'book': 45, 'lang': 'gr', 'chs': range(1, 17), 'parse': parse_greek, 'src': 'Ro.txt'},
    {'file': '1co-01-16', 'title': '고린도전서 1~16장', 'name': '고린도전서', 'book': 46, 'lang': 'gr', 'chs': range(1, 17), 'parse': parse_greek, 'src': '1Co.txt'},
    {'file': '2co-01-13', 'title': '고린도후서 1~13장', 'name': '고린도후서', 'book': 47, 'lang': 'gr', 'chs': range(1, 14), 'parse': parse_greek, 'src': '2Co.txt'},
    {'file': 'gal-01-06', 'title': '갈라디아서 1~6장', 'name': '갈라디아서', 'book': 48, 'lang': 'gr', 'chs': range(1, 7), 'parse': parse_greek, 'src': 'Gal.txt'},
    {'file': 'eph-01-06', 'title': '에베소서 1~6장', 'name': '에베소서', 'book': 49, 'lang': 'gr', 'chs': range(1, 7), 'parse': parse_greek, 'src': 'Eph.txt'},
    {'file': 'php-01-04', 'title': '빌립보서 1~4장', 'name': '빌립보서', 'book': 50, 'lang': 'gr', 'chs': range(1, 5), 'parse': parse_greek, 'src': 'Php.txt'},
    {'file': 'col-01-04', 'title': '골로새서 1~4장', 'name': '골로새서', 'book': 51, 'lang': 'gr', 'chs': range(1, 5), 'parse': parse_greek, 'src': 'Col.txt'},
    {'file': '1th-01-05', 'title': '데살로니가전서 1~5장', 'name': '데살로니가전서', 'book': 52, 'lang': 'gr', 'chs': range(1, 6), 'parse': parse_greek, 'src': '1Th.txt'},
    {'file': '2th-01-03', 'title': '데살로니가후서 1~3장', 'name': '데살로니가후서', 'book': 53, 'lang': 'gr', 'chs': range(1, 4), 'parse': parse_greek, 'src': '2Th.txt'},
    {'file': '1ti-01-06', 'title': '디모데전서 1~6장', 'name': '디모데전서', 'book': 54, 'lang': 'gr', 'chs': range(1, 7), 'parse': parse_greek, 'src': '1Ti.txt'},
    {'file': '2ti-01-04', 'title': '디모데후서 1~4장', 'name': '디모데후서', 'book': 55, 'lang': 'gr', 'chs': range(1, 5), 'parse': parse_greek, 'src': '2Ti.txt'},
    {'file': 'tit-01-03', 'title': '디도서 1~3장', 'name': '디도서', 'book': 56, 'lang': 'gr', 'chs': range(1, 4), 'parse': parse_greek, 'src': 'Tit.txt'},
    {'file': 'phm-01', 'title': '빌레몬서 1장', 'name': '빌레몬서', 'book': 57, 'lang': 'gr', 'chs': range(1, 2), 'parse': parse_greek, 'src': 'Phm.txt'},
    {'file': 'heb-01-13', 'title': '히브리서 1~13장', 'name': '히브리서', 'book': 58, 'lang': 'gr', 'chs': range(1, 14), 'parse': parse_greek, 'src': 'Heb.txt'},
    {'file': 'jas-01-05', 'title': '야고보서 1~5장', 'name': '야고보서', 'book': 59, 'lang': 'gr', 'chs': range(1, 6), 'parse': parse_greek, 'src': 'Jas.txt'},
    {'file': '1pe-01-05', 'title': '베드로전서 1~5장', 'name': '베드로전서', 'book': 60, 'lang': 'gr', 'chs': range(1, 6), 'parse': parse_greek, 'src': '1Pe.txt'},
    {'file': '2pe-01-03', 'title': '베드로후서 1~3장', 'name': '베드로후서', 'book': 61, 'lang': 'gr', 'chs': range(1, 4), 'parse': parse_greek, 'src': '2Pe.txt'},
    {'file': '1jn-01-05', 'title': '요한일서 1~5장', 'name': '요한일서', 'book': 62, 'lang': 'gr', 'chs': range(1, 6), 'parse': parse_greek, 'src': '1Jn.txt'},
    {'file': '2jn-01', 'title': '요한이서 1장', 'name': '요한이서', 'book': 63, 'lang': 'gr', 'chs': range(1, 2), 'parse': parse_greek, 'src': '2Jn.txt'},
    {'file': '3jn-01', 'title': '요한삼서 1장', 'name': '요한삼서', 'book': 64, 'lang': 'gr', 'chs': range(1, 2), 'parse': parse_greek, 'src': '3Jn.txt'},
    {'file': 'jud-01', 'title': '유다서 1장', 'name': '유다서', 'book': 65, 'lang': 'gr', 'chs': range(1, 2), 'parse': parse_greek, 'src': 'Jud.txt'},
    {'file': 'rev-01-22', 'title': '요한계시록 1~22장', 'name': '요한계시록', 'book': 66, 'lang': 'gr', 'chs': range(1, 23), 'parse': parse_greek, 'src': 'Rev.txt'},
]

manifest = []
for part in PARTS:
    used.clear()
    chapters = []
    for ch in part['chs']:
        words = part['parse'](part['src'], ch)
        ko, en = side_text('korean', part['book'], ch), side_text('kjv', part['book'], ch)
        for n in NO_ORIGINAL.get((part['book'], ch), []):
            words[n] = []
        assert set(ko) == set(en) == set(words), (part['name'], ch, len(ko), len(en), len(words))
        chapters.append({'id': f"{part['name']} {ch}{part.get('unit', '장')}", 'lang': part['lang'],
                         'verses': [{'n': n, 'ko': ko[n], 'en': en[n], 'w': words[n]} for n in sorted(words)]})
    path = OUT / f"{part['file']}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({'chapters': chapters, 'lex': used}, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    manifest.append({'file': part['file'], 'title': part['title'], 'chapters': [c['id'] for c in chapters]})
    print(part['title'], '절', sum(len(c['verses']) for c in chapters), '표제어', len(used), 'KB', path.stat().st_size // 1024)
(OUT.parent / 'manifest.json').write_text(json.dumps(manifest, ensure_ascii=False), encoding='utf-8')

print('스트롱 미연결 헬라어:', list(unmatched))
print('뜻풀이 없음:', len(missing))
if missing:
    (HERE / '_missing.txt').write_text('\n'.join(f'{k} {v}' for k, v in sorted(missing.items(), key=lambda x: (x[0][0], int(x[0][1:])))), encoding='utf-8')
