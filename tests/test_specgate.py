"""18 executable pytest tests mapped 1-to-1 to SpecGate TZ v1.1."""

import pytest

from specgate import SpecAnalyzer, analyze_text


GOLD_SPEC = """
# Техническое задание: SpecGate v1.1
Владелец: Бахтияров Абылай | Версия: v1.1 | Статус: Утверждено | Дата: 28.12.2026

## 1. Общие сведения
Автоматизированная система проверки качества ТЗ.

## 2. Назначение и цели создания
Сокращение возвратов ТЗ на доработку на 30%.

## 3. Характеристика объектов автоматизации
Продакт-менеджеры, системные аналитики, QA.

## 4. Требования к системе
Функциональные требования: проверка разделов ГОСТ, поиск воды, оценка NFR.
Нефункциональные требования:
- Время ответа: p95 < 150 мс при нагрузке до 300 RPS.
- Доступность: >= 99.9%.
- Защита: AES-256, лимит 60/мин (HTTP 429), валидация HTTP 400.

Критерии приемки:
Дано: пользователь загрузил ТЗ в формате Markdown.
Когда: нажимает кнопку проверки.
Тогда: система возвращает оценку 0-100 и список правок за < 150 мс.

Что не делаем в MVP:
Не делаем интеграцию с Confluence и платную генерацию PDF через внешние API.

## 5. Состав и содержание работ
Спринт 1: движок правил. Спринт 2: интерфейс и тесты.

## 6. Порядок контроля и приемки
Автотесты pytest (18/18) и ручная приемка.

## 7. Подготовка объекта к вводу
Публикация на GitHub Pages и инструкция запуска.

## 8. Требования к документированию
ТЗ v1.1, README, отчет тестирования.

## 9. Источники разработки
ГОСТ 34.602-2020, материалы Product Bee Модуль 5.
"""

BAD_SPEC = "Нужно сделать быстро и удобно, чтобы был красивый и современный интерфейс без сбоев при большой нагрузке."


def test_01_fr01_gold_spec_scores_grade_a():
    res = analyze_text(GOLD_SPEC, title="SpecGate Gold")
    assert res.total_score >= 95
    assert len(res.gost_found) == 9
    assert res.gost_missing == []
    assert res.grade.startswith("A")


def test_02_fr01_bad_spec_scores_draft_d():
    res = analyze_text(BAD_SPEC, title="Weak Brief")
    assert res.total_score < 20
    assert res.grade.startswith("D")
    assert len(res.gost_missing) == 9


def test_03_ec01_empty_spec_rejected():
    with pytest.raises(ValueError) as exc:
        analyze_text("   \n\t  ")
    assert "EMPTY_SPEC" in str(exc.value)


def test_04_ec02_oversized_spec_rejected():
    huge = "a" * 300_001
    with pytest.raises(ValueError) as exc:
        analyze_text(huge)
    assert "SPEC_TOO_LARGE" in str(exc.value)


def test_05_fr02_detects_russian_vague_words():
    res = analyze_text("Система должна работать быстро, удобно и без сбоев.")
    assert "быстро" in res.vague_hits
    assert "удобно" in res.vague_hits
    assert "без сбоев" in res.vague_hits


def test_06_fr02_detects_english_vague_words():
    res = analyze_text("The app should be fast, intuitive, and seamless.")
    assert set(["fast", "intuitive", "seamless"]).issubset(set(res.vague_hits))


def test_07_fr03_extracts_measurable_nfr_metrics():
    res = analyze_text("Ответ p95 < 150 мс, 300 RPS, доступность 99.9%, шифрование AES-256, ошибка HTTP 429.")
    assert len(res.metric_hits) >= 4
    f_metrics = next(f for f in res.findings if f.rule_id == "R3")
    assert f_metrics.status == "PASS"


def test_08_ec03_no_metrics_triggers_fail():
    res = analyze_text("Нужен надежный сервис для работы отдела продаж.")
    f_metrics = next(f for f in res.findings if f.rule_id == "R3")
    assert f_metrics.status == "FAIL"
    assert f_metrics.score == 0


def test_09_fr04_detects_russian_gwt_acceptance_criteria():
    txt = "Дано: пустая корзина. Когда: добавлен товар. Тогда: итог обновился."
    res = analyze_text(txt)
    f_ac = next(f for f in res.findings if f.rule_id == "R4")
    assert f_ac.status == "PASS"
    assert f_ac.score == 15


def test_10_fr04_detects_english_gwt_acceptance_criteria():
    txt = "Given user is logged in, when clicking save, then status updates."
    res = analyze_text(txt)
    f_ac = next(f for f in res.findings if f.rule_id == "R4")
    assert f_ac.status == "PASS"


def test_11_ec04_ac_heading_without_gwt_gives_warn():
    txt = "Критерии приемки: все функции должны работать корректно."
    res = analyze_text(txt)
    f_ac = next(f for f in res.findings if f.rule_id == "R4")
    assert f_ac.status == "WARN"
    assert f_ac.score == 7


def test_12_ec05_detects_out_of_scope_ru_and_en():
    r1 = analyze_text("Что не делаем в MVP: мобильное приложение.")
    r2 = analyze_text("## Out of Scope\nNo desktop app.")
    assert next(f for f in r1.findings if f.rule_id == "R5").status == "PASS"
    assert next(f for f in r2.findings if f.rule_id == "R5").status == "PASS"


def test_13_ec06_missing_out_of_scope_fails():
    res = analyze_text("Описание функциональности системы без ограничений.")
    assert next(f for f in res.findings if f.rule_id == "R5").status == "FAIL"


def test_14_ec07_detects_document_passport_metadata():
    res = analyze_text("Владелец: Абылай. Версия: v1.2. Статус: Утверждено.")
    assert next(f for f in res.findings if f.rule_id == "R6").score == 10


def test_15_ec08_flags_leaked_api_secret_in_spec():
    fake_token = "ghp_" + "A" * 28
    res = analyze_text(f"Интеграция использует токен {fake_token} для доступа.")
    assert len(res.security_warnings) == 1
    assert "секрет" in res.security_warnings[0].lower()


def test_16_ec09_clean_spec_has_no_security_warnings():
    res = analyze_text(GOLD_SPEC)
    assert res.security_warnings == []


def test_17_nfr01_latency_under_150ms_for_large_doc():
    import time
    large = GOLD_SPEC * 50
    t0 = time.perf_counter()
    res = SpecAnalyzer().analyze(large)
    elapsed_ms = (time.perf_counter() - t0) * 1000
    assert elapsed_ms < 150.0
    assert res.total_score >= 95


def test_18_fr05_markdown_export_contains_summary_and_sections():
    md = analyze_text(GOLD_SPEC, title="DemoSpec").to_markdown()
    assert "# Отчет проверки ТЗ: DemoSpec" in md
    assert "| Правило | Статус | Баллы | Комментарий |" in md
    assert "Разделы ГОСТ 34.602-2020: 9 / 9" in md
