"""Deterministic analyzer for technical specifications (GOST 34.602-2020 + PRD).

Evaluates any Russian or English specification (.txt / .md / extracted PDF text)
against 6 scored dimensions and produces actionable fixes plus a Markdown report.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import re
from typing import Dict, List, Tuple


MAX_INPUT_CHARS = 300_000

VAGUE_WORDS_RU: Tuple[str, ...] = (
    "быстро", "удобно", "интуитивно", "красиво", "красивые", "нормально",
    "нормальной", "легко", "качественно", "хорошо", "оперативно", "современный",
    "современном", "минимальный", "надежно", "без сбоев", "высокая нагрузка",
    "большая нагрузка", "большой нагрузке", "по возможности", "как у конкурентов",
    "недорого", "простой интерфейс", "дружелюбный",
)

VAGUE_WORDS_EN: Tuple[str, ...] = (
    "fast", "user-friendly", "intuitive", "seamless", "easy to use",
    "robust", "scalable", "asap", "etc.", "somehow", "nice to have",
)

# Official 9 sections of GOST 34.602-2020 (and 34.602-89 equivalent)
GOST_SECTIONS: List[Tuple[str, str, List[str]]] = [
    ("gost_1", "1. Общие сведения", ["общие сведения", "general information", "executive summary"]),
    ("gost_2", "2. Назначение и цели создания", ["назначение и цели", "цели создания", "problem statement", "business goals"]),
    ("gost_3", "3. Характеристика объектов автоматизации", ["характеристика объектов", "объекты автоматизации", "целевая аудитория"]),
    ("gost_4", "4. Требования к системе", ["требования к системе", "функциональные требования", "functional requirements"]),
    ("gost_5", "5. Состав и содержание работ", ["состав и содержание работ", "этапы работ", "спринт", "roadmap", "milestones"]),
    ("gost_6", "6. Порядок контроля и приемки", ["порядок контроля и приемки", "приемка системы", "программа и методика испытаний", "acceptance"]),
    ("gost_7", "7. Подготовка объекта к вводу", ["подготовка объекта", "подготовке объекта", "ввод в действие", "rollout", "migration"]),
    ("gost_8", "8. Требования к документированию", ["требования к документированию", "документированию", "перечень документов"]),
    ("gost_9", "9. Источники разработки", ["источники разработки", "references", "источники"]),
]

METRIC_RE = re.compile(
    r"(?:<\s*|>\s*|<=\s*|>=\s*)?\d+(?:[.,]\d+)?\s*(?:мс|ms|сек|с\b|s\b|%|rps|рпс|kzt|тг|мин|ч\b|дн|дней|mb|gb|vcpu|ram|http\s*[245]\d\d|aes-\d+|sha-?\d+)",
    re.IGNORECASE,
)

HTTP_RE = re.compile(r"\bHTTP\s*[245]\d\d\b|\b[245]\d\d\s+(?:OK|BAD|UNAUTHORIZED|NOT_FOUND|CONFLICT|OUT_OF_STOCK)", re.IGNORECASE)

SECRET_LEAK_RE = re.compile(
    r"(?:ghp_[A-Za-z0-9]{20,}|sk-[A-Za-z0-9]{20,}|AIza[0-9A-Za-z_-]{30,}|-----BEGIN [A-Z ]+PRIVATE KEY-----)"
)


@dataclass
class RuleFinding:
    rule_id: str
    title: str
    status: str  # PASS | WARN | FAIL
    score: int
    max_score: int
    detail: str
    suggestion: str


@dataclass
class AuditResult:
    title: str
    total_score: int
    grade: str
    verdict: str
    char_count: int
    word_count: int
    gost_found: List[str]
    gost_missing: List[str]
    vague_hits: List[str]
    metric_hits: List[str]
    findings: List[RuleFinding] = field(default_factory=list)
    security_warnings: List[str] = field(default_factory=list)

    def to_markdown(self) -> str:
        lines = [
            f"# Отчет проверки ТЗ: {self.title}",
            "",
            f"- Итоговая оценка: **{self.total_score} / 100** ({self.grade})",
            f"- Вердикт: {self.verdict}",
            f"- Объем: {self.word_count} слов ({self.char_count} символов)",
            f"- Разделы ГОСТ 34.602-2020: {len(self.gost_found)} / 9",
            "",
            "## Детализация по правилам",
            "| Правило | Статус | Баллы | Комментарий |",
            "|---|---|---|---|",
        ]
        for f in self.findings:
            lines.append(f"| {f.title} | {f.status} | {f.score}/{f.max_score} | {f.detail} |")
        if self.gost_missing:
            lines.append("")
            lines.append("## Пропущенные разделы ГОСТ 34.602-2020")
            for s in self.gost_missing:
                lines.append(f"- {s}")
        if self.security_warnings:
            lines.append("")
            lines.append("## Предупреждения безопасности")
            for w in self.security_warnings:
                lines.append(f"- {w}")
        return "\n".join(lines)


class SpecAnalyzer:
    """Pure-Python deterministic specification quality auditor."""

    def analyze(self, text: str, title: str = "Без названия") -> AuditResult:
        if not isinstance(text, str) or not text.strip():
            raise ValueError("EMPTY_SPEC: Текст ТЗ пустой")
        if len(text) > MAX_INPUT_CHARS:
            raise ValueError(f"SPEC_TOO_LARGE: Превышен лимит {MAX_INPUT_CHARS} символов")

        low = text.lower()
        words = len(re.findall(r"\S+", text))

        # 0. Security check: accidentally pasted secrets/API keys
        sec_warnings: List[str] = []
        if SECRET_LEAK_RE.search(text):
            sec_warnings.append("В тексте найден потенциальный секрет или ключ API. Удалите его перед публикацией ТЗ.")

        # 1. GOST 34.602-2020 coverage (25 pts)
        gost_found: List[str] = []
        gost_missing: List[str] = []
        for _, label, markers in GOST_SECTIONS:
            if any(m in low for m in markers):
                gost_found.append(label)
            else:
                gost_missing.append(label)
        gost_score = round((len(gost_found) / len(GOST_SECTIONS)) * 25)
        gost_status = "PASS" if len(gost_found) >= 8 else ("WARN" if len(gost_found) >= 4 else "FAIL")
        f_gost = RuleFinding(
            rule_id="R1",
            title="Разделы ГОСТ 34.602-2020",
            status=gost_status,
            score=gost_score,
            max_score=25,
            detail=f"Найдено {len(gost_found)} из 9 разделов.",
            suggestion=("Все ключевые разделы на месте." if not gost_missing else f"Добавьте: {', '.join(gost_missing[:3])}."),
        )

        # 2. Vague / untestable words (20 pts)
        vague_hits = sorted({w for w in VAGUE_WORDS_RU if w in low} | {w for w in VAGUE_WORDS_EN if re.search(rf"\b{re.escape(w)}\b", low)})
        if not vague_hits:
            vague_score, vague_status = 20, "PASS"
            vague_detail = "Размытых формулировок не найдено."
            vague_sugg = "Оставьте формулировки конкретными."
        elif len(vague_hits) <= 2:
            vague_score, vague_status = 12, "WARN"
            vague_detail = f"Найдено {len(vague_hits)}: {', '.join(vague_hits)}."
            vague_sugg = "Замените общие слова на конкретные числа или сценарии."
        else:
            vague_score, vague_status = max(0, 20 - len(vague_hits) * 4), "FAIL"
            vague_detail = f"Много воды ({len(vague_hits)}): {', '.join(vague_hits[:6])}."
            vague_sugg = "Уберите субъективные прилагательные: вместо 'быстро' укажите '< 150 мс'."
        f_vague = RuleFinding(
            rule_id="R2",
            title="Конкретность (без воды)",
            status=vague_status,
            score=vague_score,
            max_score=20,
            detail=vague_detail,
            suggestion=vague_sugg,
        )

        # 3. Measurable NFR numbers (20 pts)
        raw_metrics = [m.group(0).strip() for m in METRIC_RE.finditer(text)]
        raw_http = [m.group(0).strip() for m in HTTP_RE.finditer(text)]
        metric_hits = list(dict.fromkeys(raw_metrics + raw_http))
        if len(metric_hits) >= 4:
            m_score, m_status = 20, "PASS"
        elif len(metric_hits) >= 2:
            m_score, m_status = 12, "WARN"
        elif len(metric_hits) == 1:
            m_score, m_status = 6, "WARN"
        else:
            m_score, m_status = 0, "FAIL"
        f_metrics = RuleFinding(
            rule_id="R3",
            title="Цифры в NFR и лимитах",
            status=m_status,
            score=m_score,
            max_score=20,
            detail=f"Найдено измеримых порогов: {len(metric_hits)}.",
            suggestion=("Отличная проверяемость." if m_score == 20 else "Добавьте время ответа (мс), доступность (%), нагрузку (RPS), шифрование и коды ошибок."),
        )

        # 4. Acceptance Criteria: Дано / Когда / Тогда or Given / When / Then (15 pts)
        has_ru_gwt = ("дано" in low and "когда" in low and "тогда" in low)
        has_en_gwt = ("given" in low and "when" in low and "then" in low)
        has_ac_heading = ("критерии приемки" in low or "acceptance criteria" in low)
        if has_ru_gwt or has_en_gwt:
            ac_score, ac_status = 15, "PASS"
            ac_detail = "Есть проверяемые сценарии Дано / Когда / Тогда."
            ac_sugg = "Можно напрямую превращать в автотесты."
        elif has_ac_heading:
            ac_score, ac_status = 7, "WARN"
            ac_detail = "Раздел приемки упомянут, но без формата Дано / Когда / Тогда."
            ac_sugg = "Оформите ключевые сценарии через Дано / Когда / Тогда."
        else:
            ac_score, ac_status = 0, "FAIL"
            ac_detail = "Нет критериев приемки."
            ac_sugg = "Добавьте минимум 3 сценария в формате Дано / Когда / Тогда."
        f_ac = RuleFinding(
            rule_id="R4",
            title="Критерии приемки",
            status=ac_status,
            score=ac_score,
            max_score=15,
            detail=ac_detail,
            suggestion=ac_sugg,
        )

        # 5. Out of Scope / Boundaries (10 pts)
        oos_markers = ["что не делаем", "не делаем в mvp", "вне рамок", "out of scope", "non-goals", "исключено из"]
        if any(m in low for m in oos_markers):
            oos_score, oos_status = 10, "PASS"
            oos_detail = "Границы MVP четко зафиксированы."
            oos_sugg = "Защищает команду и AI-агентов от лишних задач."
        else:
            oos_score, oos_status = 0, "FAIL"
            oos_detail = "Нет раздела с границами (что НЕ делаем)."
            oos_sugg = "Явно перечислите функции, отложенные на следующие версии."
        f_oos = RuleFinding(
            rule_id="R5",
            title="Границы MVP (что не делаем)",
            status=oos_status,
            score=oos_score,
            max_score=10,
            detail=oos_detail,
            suggestion=oos_sugg,
        )

        # 6. Document Passport: Owner + Version + Date/Status (10 pts)
        has_owner = any(k in low for k in ["владелец", "автор", "заказчик", "owner", "author"])
        has_ver = any(k in low for k in ["версия", "v1.", "v2.", "version"])
        has_date_status = any(k in low for k in ["статус", "дата", "утверждено", "status", "draft", "in review", "target release"])
        meta_count = sum([has_owner, has_ver, has_date_status])
        meta_score = {3: 10, 2: 7, 1: 3, 0: 0}[meta_count]
        meta_status = "PASS" if meta_count == 3 else ("WARN" if meta_count >= 1 else "FAIL")
        f_meta = RuleFinding(
            rule_id="R6",
            title="Паспорт документа",
            status=meta_status,
            score=meta_score,
            max_score=10,
            detail=f"Заполнено атрибутов: {meta_count} из 3 (владелец, версия, статус/дата).",
            suggestion=("Документ актуален и управляем." if meta_count == 3 else "Укажите владельца, версию и дату обновления."),
        )

        findings = [f_gost, f_vague, f_metrics, f_ac, f_oos, f_meta]
        total = max(0, min(100, sum(f.score for f in findings)))

        if total >= 85:
            grade, verdict = "A (Эталон)", "Готово к передаче в разработку и QA."
        elif total >= 65:
            grade, verdict = "B (Хорошо)", "Можно брать в работу после мелких правок."
        elif total >= 40:
            grade, verdict = "C (Сыро)", "Высокий риск споров и переделок в спринте."
        else:
            grade, verdict = "D (Черновик)", "Передавать в разработку нельзя: нет цифр, границ и критериев приемки."

        return AuditResult(
            title=title,
            total_score=total,
            grade=grade,
            verdict=verdict,
            char_count=len(text),
            word_count=words,
            gost_found=gost_found,
            gost_missing=gost_missing,
            vague_hits=vague_hits,
            metric_hits=metric_hits[:15],
            findings=findings,
            security_warnings=sec_warnings,
        )


def analyze_text(text: str, title: str = "Без названия") -> AuditResult:
    return SpecAnalyzer().analyze(text, title=title)
