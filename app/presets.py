"""presets.py — 테마, 프리셋, 목적별 슬라이드 구조 상수"""

BUILTIN_PRESETS = {
    "consulting-deck": {
        "COLORS": {
            "primary": "0F172A",
            "secondary": "384455",
            "accent": "3B82F6",
            "white": "FFFFFF",
            "bg": "F8FAFC",
            "textDark": "1E293B",
            "textMid": "475569",
            "textLight": "94A3B8",
            "chart1": "3B82F6",
            "chart2": "10B981",
            "chart3": "F59E0B",
            "divider": "E2E8F0",
        },
        "FONTS": {"heading": "Pretendard", "body": "Pretendard"},
        "description": "다크 네이비, 데이터 중심, 퍼널",
    },
    "startup-pitch": {
        "COLORS": {
            "primary": "6366F1",
            "secondary": "EC4899",
            "accent": "8B5CF6",
            "white": "FFFFFF",
            "bg": "FFFFFF",
            "textDark": "0F172A",
            "textMid": "4B5563",
            "textLight": "9CA3AF",
            "hero": "F5F3FF",
            "success": "10B981",
            "warning": "F59E0B",
        },
        "FONTS": {"heading": "Pretendard", "body": "Pretendard"},
        "description": "스토리 중심, 그라디언트 액센트",
    },
    "education": {
        "COLORS": {
            "primary": "1D4ED8",
            "secondary": "F97316",
            "accent": "2563EB",
            "white": "FFFFFF",
            "bg": "F8FAFC",
            "textDark": "1E293B",
            "textMid": "475569",
            "textLight": "94A3B8",
        },
        "FONTS": {"heading": "Pretendard", "body": "Pretendard"},
        "description": "아이콘 그리드, 타임라인, 스텝",
    },
    "corporate-report": {
        "COLORS": {
            "primary": "1E3A5F",
            "secondary": "D4AF37",
            "accent": "2563EB",
            "white": "FFFFFF",
            "bg": "F8F9FA",
            "textDark": "212529",
            "textMid": "6C757D",
            "textLight": "ADB5BD",
        },
        "FONTS": {"heading": "Pretendard", "body": "Pretendard"},
        "description": "KPI 대시보드, 테이블",
    },
    "creative": {
        "COLORS": {
            "primary": "111111",
            "secondary": "F5F5F5",
            "accent": "FF6B6B",
            "white": "FFFFFF",
            "bg": "FFFFFF",
            "textDark": "111111",
            "textMid": "666666",
            "textLight": "999999",
        },
        "FONTS": {"heading": "Pretendard", "body": "Pretendard"},
        "description": "미니멀, 벤토 그리드",
    },
}

COLOR_PALETTES = {
    "midnight-executive": {"primary": "1E2761", "secondary": "CADCFC", "accent": "FFFFFF"},
    "forest-moss": {"primary": "2C5F2D", "secondary": "97BC62", "accent": "F5F5F5"},
    "coral-energy": {"primary": "F96167", "secondary": "F9E795", "accent": "2F3C7E"},
    "warm-terracotta": {"primary": "B85042", "secondary": "E7E8D1", "accent": "A7BEAE"},
    "ocean-gradient": {"primary": "065A82", "secondary": "1C7293", "accent": "21295C"},
    "charcoal-minimal": {"primary": "36454F", "secondary": "F2F2F2", "accent": "212121"},
    "teal-trust": {"primary": "028090", "secondary": "00A896", "accent": "02C39A"},
    "berry-cream": {"primary": "6D2E46", "secondary": "A26769", "accent": "ECE2D0"},
    "sage-calm": {"primary": "84B59F", "secondary": "69A297", "accent": "50808E"},
    "cherry-bold": {"primary": "990011", "secondary": "FCF6F5", "accent": "2F3C7E"},
}

PURPOSE_STRUCTURES = {
    "report": {
        "label": "사내 보고",
        "structure": "커버→Executive Summary→핵심 내용→이슈/리스크→다음 단계",
        "slide_range": "10~15",
        "tone": "네이비 + 골드 accent",
        "preset_hint": "corporate-report",
    },
    "proposal": {
        "label": "제안서",
        "structure": "커버→현황분석→문제정의→제안내용→기대효과→실행계획→예산→CTA",
        "slide_range": "15~20",
        "tone": "다크그레이 + 틸 accent",
        "preset_hint": "consulting-deck",
    },
    "education": {
        "label": "교육/강의",
        "structure": "커버→아젠다→섹션별 개념→심화→요약→Q&A",
        "slide_range": "12~15",
        "tone": "블루 + 오렌지 accent",
        "preset_hint": "education",
    },
    "pitch": {
        "label": "투자 유치/피칭",
        "structure": "커버→문제→시장→솔루션→경쟁비교→비즈모델→트랙션→팀→로드맵→투자요청→CTA",
        "slide_range": "14~20",
        "tone": "딥그린/네이비 + 틸 accent",
        "preset_hint": "startup-pitch",
    },
    "seminar": {
        "label": "세미나/컨퍼런스",
        "structure": "커버→아젠다→핵심주장→근거1~3→사례→시사점→Q&A",
        "slide_range": "12~15",
        "tone": "블랙 + 레드 accent",
        "preset_hint": "creative",
    },
}

PALETTE_MATCHING_GUIDE = """| 주제 카테고리 | 추천 팔레트 |
|---|---|
| 금융 / 투자 | midnight-executive, charcoal-minimal |
| 환경 / 지속가능성 | forest-moss, sage-calm, teal-trust |
| 스타트업 / 테크 | coral-energy, teal-trust |
| 식품 / 라이프스타일 | warm-terracotta, berry-cream |
| 해양 / 물류 | ocean-gradient |
| 헬스케어 / 웰니스 | sage-calm, teal-trust |
| 패션 / 뷰티 | berry-cream, cherry-bold |
| 교육 / 학술 | midnight-executive, charcoal-minimal |
| 에너지 / 제조 | coral-energy, ocean-gradient |
| 미디어 / 크리에이티브 | cherry-bold, charcoal-minimal |
"""

THEME_OPTIONS: dict = {"auto": {"label": "자동 선택", "group": "자동"}}

for _key, _preset in BUILTIN_PRESETS.items():
    THEME_OPTIONS[_key] = {
        "label": _key.replace("-", " ").title(),
        "group": "빌트인 프리셋",
        "description": _preset.get("description", ""),
    }

for _key, _palette in COLOR_PALETTES.items():
    THEME_OPTIONS[_key] = {
        "label": _key.replace("-", " ").title(),
        "group": "색상 팔레트",
        "colors": _palette,
    }
