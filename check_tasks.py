"""Небольшие проверки заданий: python check_tasks.py или --task 1."""

import argparse
from types import SimpleNamespace

import student_tasks as tasks


def check_attack():
    assert tasks.attack_damage(19, 7) == 12
    assert tasks.attack_damage(4, 9) == 1
    assert tasks.attack_damage(7, 7) == 1


def check_healing():
    assert tasks.healing(40, 100, 55) == 55
    assert tasks.healing(90, 100, 55) == 10
    assert tasks.healing(100, 100, 55) == 0
    assert tasks.healing(0, 100, 55) == 55


def check_mana():
    assert tasks.can_cast(7, 4) is True
    assert tasks.can_cast(4, 4) is True
    assert tasks.can_cast(3, 4) is False
    assert tasks.can_cast(0, 4) is False


def check_experience():
    hero = SimpleNamespace(level=1, xp=0, hp=30, max_hp=100,
                           mp=2, max_mp=20, attack=10, defense=4)
    assert tasks.gain_experience(hero, 20) == 0
    assert (hero.level, hero.xp, hero.hp, hero.mp) == (1, 20, 30, 2)
    assert tasks.gain_experience(hero, 55) == 2
    assert (hero.level, hero.xp) == (3, 3)
    assert (hero.max_hp, hero.hp, hero.max_mp, hero.mp) == (124, 124, 28, 28)
    assert (hero.attack, hero.defense) == (16, 6)
    hero.level = 20
    assert tasks.gain_experience(hero, 10000) == 0


def check_magic():
    assert tasks.spell_damage(25, "лёд", "лёд") == 50
    assert tasks.spell_damage(25, "огонь", "лёд") == 25


def check_gate():
    assert tasks.can_open_final([]) is False
    assert tasks.can_open_final(["лес", "лёд"]) is False
    assert tasks.can_open_final(["лес", "лес", "лёд"]) is False
    assert tasks.can_open_final(["пламя", "лес", "лёд"]) is True


CHECKS = [check_attack, check_healing, check_mana, check_experience,
          check_magic, check_gate]

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--task", type=int, choices=range(1, 7))
    args = parser.parse_args()
    failed = 0
    for number, check in enumerate(CHECKS, 1):
        if args.task and args.task != number:
            continue
        try:
            check()
            print(f"Задание {number}: готово")
        except Exception as error:
            failed += 1
            print(f"Задание {number}: пока не готово ({type(error).__name__})")
    raise SystemExit(1 if failed else 0)
