"""Консольный интерфейс экспертной системы.

Запуск:  python -m app.cli
"""
from __future__ import annotations

from .data import CATALOG, CONTROL, read_tracks
from .kb import Case, get_kb
from .ml import load_model, predict_proba

MENU = """
1 - классифицировать произведение из каталога
2 - описать произведение вручную
3 - путь между понятиями в семантической сети
4 - разобрать звуковой файл (WAV/MP3)
0 - выход"""


def ask(prompt: str, cast=str, allow_empty=True):
    while True:
        raw = input(prompt).strip()
        if not raw and allow_empty:
            return None
        try:
            return cast(raw.replace(',', '.'))
        except ValueError:
            print('  некорректное значение, повторите')


def pick_codes(title: str, vocab: dict) -> dict[str, float]:
    codes = list(vocab)
    print(f'\n{title}:')
    for i, c in enumerate(codes, 1):
        print(f'  {i:2d}. {vocab[c][0]}')
    raw = input('номера через пробел (пусто - ничего): ').split()
    return {codes[int(x) - 1]: 1.0 for x in raw if x.isdigit() and 0 < int(x) <= len(codes)}


def report(case: Case) -> None:
    kb = get_kb()
    kb.set_case(case)
    ranking = kb.classify('backward')
    probs = predict_proba(load_model(), case)
    hybrid = kb.hybrid(probs)
    print('\nПравила:', ', '.join(f'{kb.genres[g][0]} {cf:.2f}' for g, cf in ranking[:3]) or 'нет ответа')
    print('ML:     ', ', '.join(f'{kb.genres[g][0]} {p:.2f}'
                                 for g, p in sorted(probs.items(), key=lambda x: -x[1])[:3]))
    print('Гибрид: ', ', '.join(f"{kb.genres[h['genre']][0]} {h['final']:.2f}" for h in hybrid[:3]))
    best = (ranking or [(hybrid[0]['genre'], 0)])[0][0] if (ranking or hybrid) else None
    if best is None:
        return
    for axis, values in kb.axes().items():
        if values:
            print(f'  {axis:9s}: {values[0][1]} ({values[0][2]:.2f})')
    if ranking and input('\nПоказать объяснение? (д/н) ').lower().startswith('д'):
        print('\n'.join(kb.explain(best)))


def main() -> None:
    kb = get_kb()
    tracks = {t.id: t for t in read_tracks(CATALOG) + read_tracks(CONTROL)}
    print('Экспертная система классификации музыкальных произведений')
    while True:
        print(MENU)
        try:
            choice = input('> ').strip()
        except EOFError:  # конец ввода (Ctrl+Z / Ctrl+D) - тот же выход
            break
        if choice == '0':
            break
        if choice == '1':
            for t in tracks.values():
                print(f'  {t.id:3d}. {t.artist} - {t.title}')
            tid = ask('номер произведения: ', int)
            if tid in tracks:
                t = tracks[tid]
                print(f'\n{t.artist} - {t.title} (эталон: {kb.genres[t.genre][0]})')
                report(t.case)
        elif choice == '2':
            case = Case(year=ask('год создания: ', int), bpm=ask('темп, уд/мин: ', float),
                        mode=ask('лад (major/minor): '), energy=ask('энергия 0-1: ', float),
                        acoustic=ask('акустичность 0-1: ', float))
            case.instruments = pick_codes('Инструменты', kb.instruments)
            case.traits = pick_codes('Приёмы', kb.traits)
            report(case)
        elif choice == '4':
            from .audio import analyze
            path = input('путь к файлу: ').strip().strip('"')
            try:
                r = analyze(path)
            except Exception as e:
                print('  ошибка:', e)
                continue
            print(f'  темп {r.bpm} (варианты {r.bpm_alternatives}), {r.key}, энергия {r.energy}, '
                  f'приёмы: {", ".join(r.traits) or "нет"}')
            fixed = ask('верный темп (пусто - оставить): ', float)
            case = r.to_case(pick_codes('Инструменты', kb.instruments))
            case.year = ask('год создания (пусто - неизвестен): ', int)
            if fixed:
                case.bpm = fixed
            report(case)
        elif choice == '3':
            a, b = input('от понятия (код): ').strip(), input('до понятия (код): ').strip()
            try:
                print('\n'.join(kb.semantic_path(a, b)) or 'путь не найден')
            except ValueError as e:
                print(e)


if __name__ == '__main__':
    main()
