"""Claude's drafts of a script, sent back with their problems until one passes every check."""
import json
import re

from write_script import read_json, spoken

count = lambda text: len(re.findall(r"\w+", spoken(text)))


def attempts(ask, prompt, check, verify, frame, low, high, tries=7, whole=None):
    """prompt(feedback) and verify(draft) give the texts to send; check(scenes) the errors, and whole(draft) too; frame, the opening and the end."""
    feedback, around = "", sum(count(s["say"]) for s in frame)
    for n in range(tries):
        try:
            draft = read_json(ask(prompt(feedback)))
            errors = check(draft["scenes"]) + (whole(draft) if whole else [])
            words = around + sum(count(s["say"]) for s in draft["scenes"]) if not errors else 0
            if words > high:
                errors = [f"narração longa demais: corte {words - high + 5} palavras"]
            elif words and words < low:
                errors = [f"narração curta demais: acrescente {low - words + 5} palavras, com fatos dados"]
            if not errors:
                errors = read_json(ask(verify(json.dumps(draft, ensure_ascii=False, indent=1))))["problems"]
        except (ValueError, KeyError, TypeError, AttributeError, IndexError) as e:
            draft, errors = {}, [f"JSON inválido: {e!r}"]
        if not errors:
            return draft["scenes"]
        print(f"attempt {n + 1}: {errors}", flush=True)
        feedback = f"\n\nSua versão anterior:\n{json.dumps(draft, ensure_ascii=False)}\n\nCorrija estes problemas:\n- " + "\n- ".join(map(str, errors))
    raise SystemExit("no valid script: there is no video in this edition")
