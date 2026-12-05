def attack_damage(attack, defense):
    return 1


def healing(hp, max_hp, power):
    return 0


def can_cast(mp, cost):
    return False


def gain_experience(hero, amount):
    hero.xp += amount
    return 0


def spell_damage(power, element, weakness):
    return power


def can_open_final(shards):
    return False
