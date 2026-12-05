"""Кристальный фонарь — учебная пошаговая JRPG."""

import json
from pathlib import Path
import random
import sys

import pygame

import content
import student_tasks


ROOT = Path(__file__).resolve().parent
TILE = 32
SCREEN = (1120, 800)
INK = (231, 236, 248)
MUTED = (150, 169, 196)
GOLD = (246, 202, 112)
BLUE = (22, 32, 57)
ACTIONS = ["Атака", "Огонь · 4 MP", "Лёд · 4 MP", "Лечение · 5 MP",
           "Зелье", "Защита", "Побег"]
TOWER = {
    "id": "tower", "name": "Погасший маяк", "shard": "свет",
    "color": (57, 48, 87), "wall": (29, 27, 49),
    "enemy": "Рыцарь тумана", "boss": "Пожиратель света", "weak": "лёд",
    "intro": ["Три осколка вспыхивают одновременно. Дверь маяка открыта. На вершине кто-то ждёт возвращения света.",
              "Мира: Если разобьём оболочку тени, кристалл займёт своё место. Проверим припасы: впереди пять последних этажей."],
    "lore": ["Дневник смотрителя маяка: «Тень не умеет создавать свет. Она лишь прячет его. Даже маленького огонька достаточно, если нести его вместе».",
             "Лев: Отсюда видна деревня. У колодца горят фонари. Они верят, что мы вернёмся.",
             "Ника: Свет проникает всё выше. Не отдавайте тени то, что мы уже собрали. Защита поможет пережить её сильный удар.",
             "Запись смотрителя: «На четвёртом этаже туман казался непроходимым. Но я услышал голоса внизу и сделал ещё один шаг».",
             "Ника: Оправа цела! Последний противник черпает силу из осколков. Чередуйте защиту и лечение, не оставляйте друзей без здоровья."],
    "ending": "Кристалл собирается в оправе. Свет проходит через туман, и долина встречает первое ясное утро. Хранители свободны. Дорога домой снова открыта.",
}


class Hero:
    def __init__(self, name, job, hp, mp, attack, defense, color):
        self.name = name
        self.job = job
        self.max_hp = hp
        self.hp = hp
        self.max_mp = mp
        self.mp = mp
        self.attack = attack
        self.defense = defense
        self.color = color
        self.level = 1
        self.xp = 0
        self.guarding = False


class Game:
    def __init__(self, teacher=False):
        pygame.init()
        desktop = pygame.display.get_desktop_sizes()[0]
        scale = min(0.9, (desktop[0] - 60) / SCREEN[0], (desktop[1] - 100) / SCREEN[1])
        size = (int(SCREEN[0] * scale), int(SCREEN[1] * scale))
        self.window = pygame.display.set_mode(size, pygame.RESIZABLE)
        self.screen = pygame.Surface(SCREEN)
        pygame.display.set_caption("Кристальный фонарь")
        self.clock = pygame.time.Clock()
        self.font = pygame.font.SysFont("arial,dejavusans", 20)
        self.small = pygame.font.SysFont("arial,dejavusans", 16)
        self.big = pygame.font.SysFont("arial,dejavusans", 38, bold=True)
        self.rules = student_tasks
        if teacher:
            from teacher import solutions
            self.rules = solutions
        self.teacher = teacher
        self.save_path = ROOT / ("teacher_save.json" if teacher else "save.json")
        self.running = True
        self.state = "title"
        self.pages = []
        self.after_message = None
        self.reset()

    def reset(self):
        self.party = [Hero("Лев", "рыцарь", 100, 12, 19, 7, (104, 173, 235)),
                      Hero("Мира", "следопыт", 82, 20, 17, 5, (116, 210, 156)),
                      Hero("Ника", "маг", 68, 38, 12, 4, (193, 148, 236))]
        self.gold, self.potions, self.ethers = 65, 8, 5
        self.shards = []
        self.flags = set()
        self.area, self.floor = "village", 0
        self.seconds = 0
        self.battles = 0
        self.won = False
        self.selection, self.target, self.ally = 0, 0, 0
        self.enemies = []
        self.move_time = 0
        self.build_map()

    def region(self):
        return next((r for r in content.REGIONS if r["id"] == self.area), TOWER)

    def build_map(self):
        if self.area == "village":
            self.grid, self.objects, self.pos = content.make_village()
        else:
            self.grid, self.objects, self.pos = content.make_room(self.region(), self.floor)

    def key(self, suffix):
        return f"{self.area}:{self.floor}:{suffix}"

    def text(self, value, x, y, color=INK, font=None):
        self.screen.blit((font or self.font).render(str(value), True, color), (x, y))

    def panel(self, rect, color=BLUE):
        pygame.draw.rect(self.screen, color, rect, border_radius=12)
        pygame.draw.rect(self.screen, (67, 87, 124), rect, 2, border_radius=12)

    def wrap(self, text, width, font=None):
        font = font or self.font
        lines, line = [], ""
        for word in text.split():
            trial = (line + " " + word).strip()
            if font.size(trial)[0] > width and line:
                lines.append(line)
                line = word
            else:
                line = trial
        return lines + [line]

    def say(self, messages, callback=None):
        if isinstance(messages, str):
            messages = [messages]
        self.pages = []
        for message in messages:
            lines = self.wrap(message, 1010)
            self.pages.extend([lines[i:i + 4] for i in range(0, len(lines), 4)])
        self.after_message = callback

    def advance(self):
        self.pages.pop(0)
        if not self.pages and self.after_message:
            callback, self.after_message = self.after_message, None
            callback()

    def restore(self):
        for hero in self.party:
            hero.hp, hero.mp = hero.max_hp, hero.max_mp
            hero.guarding = False

    def travel(self, area, floor=0):
        self.area, self.floor = area, floor
        self.state = "map"
        self.build_map()
        self.save()
        if area != "village" and self.key("intro") not in self.flags:
            self.flags.add(self.key("intro"))
            if floor == 0:
                self.say(self.region()["intro"])

    def save(self):
        data = {"version": 1, "party": [vars(h) for h in self.party],
                "gold": self.gold, "potions": self.potions, "ethers": self.ethers,
                "shards": self.shards, "flags": sorted(self.flags),
                "area": self.area, "floor": self.floor, "pos": self.pos,
                "seconds": self.seconds, "battles": self.battles, "won": self.won}
        try:
            temporary = self.save_path.with_suffix(".json.tmp")
            temporary.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
            temporary.replace(self.save_path)
            return True
        except OSError:
            return False

    def load(self):
        try:
            data = json.loads(self.save_path.read_text(encoding="utf-8"))
            if data["version"] != 1 or data["area"] not in ["village", "tower", "forest", "ice", "fire"]:
                raise ValueError("Unknown save")
            if len(data["party"]) != 3 or data["floor"] not in range(content.FLOORS):
                raise ValueError("Invalid party or floor")
            # Проверяем весь файл до изменения текущей игры.
            heroes = []
            for record in data["party"]:
                hero = Hero("", "", 1, 0, 1, 0, (0, 0, 0))
                for field in vars(hero):
                    setattr(hero, field, record[field])
                hero.color = tuple(hero.color)
                if not 0 <= hero.hp <= hero.max_hp or hero.max_hp <= 0:
                    raise ValueError("Invalid HP")
                heroes.append(hero)
            values = {k: data[k] for k in ["gold", "potions", "ethers", "shards", "seconds", "battles", "won"]}
            flags = set(data["flags"])
            area, floor, pos = data["area"], data["floor"], tuple(data["pos"])
            region = next((r for r in content.REGIONS if r["id"] == area), TOWER)
            grid = content.make_village()[0] if area == "village" else content.make_room(region, floor)[0]
            if len(pos) != 2 or not (0 <= pos[0] < content.WIDTH and 0 <= pos[1] < content.HEIGHT):
                raise ValueError("Invalid position")
            if grid[pos[1]][pos[0]] == "#":
                raise ValueError("Position in wall")
            if not any(h.hp > 0 for h in heroes):
                raise ValueError("Party has no living heroes")
            if any(not isinstance(values[k], (int, float)) or values[k] < 0 for k in ["gold", "potions", "ethers", "seconds", "battles"]):
                raise ValueError("Invalid resources")
            if not isinstance(values["shards"], list) or not all(isinstance(s, str) for s in values["shards"]):
                raise ValueError("Invalid shards")
            self.party = heroes
            self.area, self.floor, self.flags = area, floor, flags
            for key, value in values.items():
                setattr(self, key, value)
            self.build_map()
            self.pos, self.state = pos, "ending" if self.won else "map"
            return True
        except (OSError, ValueError, KeyError, TypeError, IndexError):
            self.say("Сохранение не найдено или повреждено. Enter — вернуться к меню.")
            return False

    def new_game(self):
        self.reset()
        self.state = "map"
        self.say(content.PROLOGUE)

    def move(self, dx, dy):
        x, y = self.pos[0] + dx, self.pos[1] + dy
        if not (0 <= x < content.WIDTH and 0 <= y < content.HEIGHT):
            return
        if self.grid[y][x] == "#":
            return
        obj = self.objects.get((x, y))
        if obj and not self.cleared((x, y), obj):
            self.interact((x, y), obj)
        else:
            self.pos = (x, y)

    def cleared(self, pos, obj):
        return obj["kind"] in ("enemy", "boss", "chest") and self.key(str(pos)) in self.flags

    def inspect(self):
        x, y = self.pos
        for pos in [(x, y), (x, y - 1), (x + 1, y), (x, y + 1), (x - 1, y)]:
            if pos in self.objects and not self.cleared(pos, self.objects[pos]):
                self.interact(pos, self.objects[pos])
                return
        self.say("Здесь тихо. Ищите знаки на карте. J открывает журнал и легенду.")

    def interact(self, pos, obj):
        kind = obj["kind"]
        flag = self.key(str(pos))
        if kind in ("enemy", "boss"):
            if kind == "boss" and "boss:" + self.area in self.flags:
                return
            self.start_battle(pos, kind == "boss")
        elif kind == "chest":
            self.flags.add(flag)
            reward = obj["reward"]
            if reward == "gold":
                self.gold += 35
                message = "В сундуке 35 монет."
            elif reward == "potion":
                self.potions += 1
                message = "В сундуке 1 зелье."
            else:
                self.ethers += 1
                message = "В сундуке 1 эфир. Эфир восстанавливает ману вне боя: клавиша M."
            self.save()
            self.say(message)
        elif kind == "rune":
            self.flags.add(self.key("rune"))
            self.save()
            self.say("Руна загорается. Проход в конце этажа открыт.")
        elif kind == "lore":
            self.flags.add(flag)
            self.say(obj["text"])
        elif kind in ("well", "spring"):
            if kind == "spring" and flag in self.flags:
                self.say("Источник уже отдал свою силу. Вернитесь к колодцу в деревне, если нужен отдых.")
            else:
                self.restore()
                self.flags.add(flag)
                self.save()
                self.say("Вся команда восстановила здоровье и ману. Прогресс сохранён.")
        elif kind == "shop":
            self.state = "shop"
            self.selection = 0
        elif kind == "elder":
            self.journal()
        elif kind == "back":
            if self.floor == 0:
                self.travel("village")
            else:
                self.travel(self.area, self.floor - 1)
                exit_pos = next(p for p, o in self.objects.items() if o["kind"] == "next")
                for dx, dy in [(1, 0), (-1, 0), (0, 1), (0, -1)]:
                    x, y = exit_pos[0] + dx, exit_pos[1] + dy
                    if self.grid[y][x] == "." and (x, y) not in self.objects:
                        self.pos = (x, y)
                        break
                self.save()
        elif kind == "next":
            if self.key("rune") not in self.flags:
                self.say("Мост спит. Найдите зелёную руну + на этом этаже.")
            elif self.floor < content.FLOORS - 1:
                self.travel(self.area, self.floor + 1)
            elif "boss:" + self.area not in self.flags:
                self.say("Хранитель ещё не освобождён. Он ждёт неподалёку.")
            else:
                self.travel("village")
        elif kind in ("forest", "ice", "fire", "tower"):
            if kind == "ice" and "лес" not in self.shards:
                self.say("Северная дорога закрыта корнями. Сначала найдите лесной осколок.")
            elif kind == "fire" and "лёд" not in self.shards:
                self.say("Лавовый мост погас. Сначала найдите ледяной осколок.")
            elif kind == "tower" and not self.rules.can_open_final(self.shards):
                self.say("Маяк откроется, когда вы принесёте три осколка: лес, лёд, пламя.")
            else:
                self.travel(kind)

    def journal(self):
        goal = "Ищите лесной осколок: северный выход из деревни."
        if "лес" in self.shards:
            goal = "Ищите ледяной осколок: восточный выход из деревни."
        if "лёд" in self.shards:
            goal = "Ищите огненный осколок: южный выход из деревни."
        if "пламя" in self.shards:
            goal = "Все осколки найдены! Западный выход ведёт к маяку."
        self.say([goal, "Знаки: ! — отряд, B — хранитель, + — руна, C — сундук, ? — запись, ~ — источник, < и > — переходы. Проход открывает руна на текущем этаже.",
                  "В бою: стрелки — команда, Enter — выполнить, Tab — другой враг, H — герой для лечения. Погибшего героя можно поднять зельем или лечением. Защита действует до его следующего хода.",
                  "Вне боя: H — выбрать героя, P — зелье, M — эфир (16 MP). Колодец в деревне бесплатный. F5 — сохранить; Esc — меню. Сохранение также происходит после боя и перехода."])

    def start_battle(self, pos, boss):
        self.battle_pos, self.is_boss = pos, boss
        tier = ["forest", "ice", "fire", "tower"].index(self.area)
        self.tier = tier
        self.enemies = []
        count = 1 if boss else 2 + (self.floor >= 3)
        for i in range(count):
            hp = 480 + tier * 280 if boss else 55 + tier * 35 + self.floor * 12
            self.enemies.append({"name": self.region()["boss"] if boss else self.region()["enemy"] + f" {i + 1}",
                                 "hp": hp, "max_hp": hp, "attack": 17 + tier * 7 + (12 if boss else 0),
                                 "defense": 4 + tier * 2,
                                 "weakness": self.region()["weak"] if i % 2 == 0 else ("лёд" if self.region()["weak"] == "огонь" else "огонь")})
        self.round = 1
        self.actor = next(i for i, h in enumerate(self.party) if h.hp > 0)
        for h in self.party:
            h.guarding = False
        self.selection, self.target, self.ally = 0, 0, self.actor
        self.state = "battle"
        self.say(f"{'Хранитель' if boss else 'Встреча'}: {self.enemies[0]['name']}. У противников может быть разная слабость: выбирайте цель клавишей Tab.")

    def use_potion(self, hero):
        if self.potions <= 0:
            return "Зелья закончились.", False
        amount = self.rules.healing(hero.hp, hero.max_hp, 55)
        if amount <= 0:
            return "Лечение не восстановило HP. Проверьте здоровье и функцию healing.", False
        hero.hp += amount
        self.potions -= 1
        return f"{hero.name} восстанавливает {amount} HP.", True

    def action(self):
        hero = self.party[self.actor]
        alive = [i for i, e in enumerate(self.enemies) if e["hp"] > 0]
        if self.target not in alive:
            self.target = alive[0]
        enemy = self.enemies[self.target]
        action = self.selection
        hero.guarding = False
        if action == 0:
            damage = self.rules.attack_damage(hero.attack + random.randint(0, 3), enemy["defense"])
            enemy["hp"] = max(0, enemy["hp"] - damage)
            message = f"{hero.name}: атака! {enemy['name']} теряет {damage} HP."
        elif action in (1, 2, 3):
            cost = 5 if action == 3 else 4
            if not self.rules.can_cast(hero.mp, cost):
                self.say("Недостаточно маны или функция can_cast пока не готова. Выберите другую команду.")
                return
            if action == 3:
                target = self.party[self.ally]
                amount = self.rules.healing(target.hp, target.max_hp, 40 + hero.level * 6)
                if amount <= 0:
                    self.say("Лечение не подействовало. Выберите раненого героя клавишей H или проверьте healing.")
                    return
                target.hp += amount
                message = f"{hero.name} лечит {target.name}: +{amount} HP."
            else:
                element = "огонь" if action == 1 else "лёд"
                power = 18 + hero.level * 5 + (10 if hero.job == "маг" else 0)
                damage = self.rules.spell_damage(power, element, enemy["weakness"])
                enemy["hp"] = max(0, enemy["hp"] - damage)
                message = f"{hero.name}: {element}! {enemy['name']} теряет {damage} HP."
            hero.mp -= cost
        elif action == 4:
            message, used = self.use_potion(self.party[self.ally])
            if not used:
                self.say(message)
                return
        elif action == 5:
            hero.guarding = True
            message = f"{hero.name} защищается. Входящий урон уменьшен вдвое."
        else:
            if self.is_boss:
                self.say("От хранителя нельзя убежать. Используйте защиту и лечение.")
                return
            if random.random() < 0.75:
                self.state = "map"
                self.say("Вы отступили. Отряд остался на месте, его здоровье восстановится к следующей встрече.")
                return
            message = "Побег не удался!"
        self.say(message, self.next_turn)

    def next_turn(self):
        if all(e["hp"] <= 0 for e in self.enemies):
            self.victory()
            return
        for i in range(self.actor + 1, len(self.party)):
            if self.party[i].hp > 0:
                self.actor, self.selection = i, 0
                return
        messages = []
        for enemy in self.enemies:
            if enemy["hp"] <= 0:
                continue
            living = [h for h in self.party if h.hp > 0]
            if not living:
                break
            targets = living if self.is_boss and self.round % 3 == 0 else [random.choice(living)]
            for h in targets:
                damage = max(1, enemy["attack"] - h.defense + random.randint(0, 3))
                if h.guarding:
                    damage = max(1, damage // 2)
                h.hp = max(0, h.hp - damage)
                messages.append(f"{enemy['name']} → {h.name}: {damage} урона.")
        if not any(h.hp > 0 for h in self.party):
            self.gold = max(0, self.gold - 15)
            self.restore()
            self.travel("village")
            self.say("Команда вернулась в деревню. Потеряно до 15 монет. Осколки, уровни и открытые сундуки сохранены. Отдохните и попробуйте снова.")
            return
        self.round += 1
        self.actor = next(i for i, h in enumerate(self.party) if h.hp > 0)
        self.selection = 0
        self.say(" ".join(messages))

    def victory(self):
        self.flags.add(self.key(str(self.battle_pos)))
        self.battles += 1
        xp = (18 + self.tier * 9) * (3 if self.is_boss else 1)
        gold = 18 + self.tier * 9
        self.gold += gold
        bonus = self.battles % 4 == 0
        self.potions += int(bonus)
        messages = [f"Победа! Каждый получает {xp} опыта. Найдено {gold} монет." + (" И 1 зелье!" if bonus else "")]
        for hero in self.party:
            gained = self.rules.gain_experience(hero, xp)
            if gained:
                messages.append(f"{hero.name}: уровень {hero.level} (+{gained})! Здоровье и мана восстановлены.")
            if hero.hp == 0:
                hero.hp = 1
        self.state = "map"
        if self.is_boss:
            self.flags.add("boss:" + self.area)
            messages.append(self.region()["ending"])
            if self.area == "tower":
                self.won = True
                self.state = "ending"
            elif self.region()["shard"] not in self.shards:
                self.shards.append(self.region()["shard"])
                messages.append("Осколок найден! Выход > ведёт в деревню. Можно отдохнуть и купить припасы.")
        self.save()
        self.say(messages)

    def buy(self):
        if self.selection == 2:
            self.state = "map"
            return
        price = [15, 20][self.selection]
        if self.gold < price:
            self.say("Не хватает монет.")
            return
        self.gold -= price
        if self.selection == 0:
            self.potions += 1
        else:
            self.ethers += 1
        self.save()
        self.say("Спасибо за покупку!")

    def keydown(self, key):
        if self.pages:
            if key in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_e):
                self.advance()
            return
        if self.state == "title":
            if key == pygame.K_n:
                if self.save_path.exists():
                    self.state = "confirm_new"
                else:
                    self.new_game()
            elif key in (pygame.K_RETURN, pygame.K_F9):
                self.load()
            elif key == pygame.K_ESCAPE:
                self.running = False
        elif self.state == "confirm_new":
            if key == pygame.K_n:
                self.new_game()
            elif key == pygame.K_ESCAPE:
                self.state = "title"
        elif self.state == "pause":
            if key == pygame.K_ESCAPE:
                self.state = "map"
            elif key == pygame.K_s:
                self.say("Прогресс сохранён." if self.save() else "Не удалось записать сохранение.")
            elif key == pygame.K_q:
                if self.save():
                    self.state = "title"
                else:
                    self.say("Не удалось записать сохранение. Закройте окно, чтобы выйти без сохранения.")
        elif self.state == "shop":
            if key in (pygame.K_UP, pygame.K_w):
                self.selection = (self.selection - 1) % 3
            elif key in (pygame.K_DOWN, pygame.K_s):
                self.selection = (self.selection + 1) % 3
            elif key in (pygame.K_RETURN, pygame.K_e):
                self.buy()
            elif key == pygame.K_ESCAPE:
                self.state = "map"
        elif self.state == "battle":
            if key in (pygame.K_UP, pygame.K_w):
                self.selection = (self.selection - 1) % len(ACTIONS)
            elif key in (pygame.K_DOWN, pygame.K_s):
                self.selection = (self.selection + 1) % len(ACTIONS)
            elif key == pygame.K_TAB:
                alive = [i for i, e in enumerate(self.enemies) if e["hp"] > 0]
                self.target = next((i for i in alive if i > self.target), alive[0])
            elif key == pygame.K_h:
                self.ally = (self.ally + 1) % 3
            elif key in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_e):
                self.action()
        elif self.state == "ending":
            if key == pygame.K_ESCAPE:
                self.state = "title"
        elif self.state == "map":
            if key == pygame.K_ESCAPE:
                self.state = "pause"
            elif key in (pygame.K_RETURN, pygame.K_e):
                self.inspect()
            elif key == pygame.K_j:
                self.journal()
            elif key == pygame.K_F5:
                self.say("Прогресс сохранён." if self.save() else "Не удалось записать сохранение.")
            elif key == pygame.K_h:
                self.ally = (self.ally + 1) % 3
            elif key == pygame.K_p:
                self.say(self.use_potion(self.party[self.ally])[0])
            elif key == pygame.K_m:
                h = self.party[self.ally]
                if self.ethers > 0 and h.mp < h.max_mp:
                    h.mp = min(h.max_mp, h.mp + 16)
                    self.ethers -= 1
                    self.say(f"{h.name}: восстановлено до 16 MP.")
                else:
                    self.say("Нет эфира или мана уже полная.")

    def bar(self, x, y, width, value, maximum, color):
        pygame.draw.rect(self.screen, (15, 22, 39), (x, y, width, 9), border_radius=4)
        pygame.draw.rect(self.screen, color, (x, y, max(0, int(width * value / max(1, maximum))), 9), border_radius=4)

    def character(self, x, y, color, scale=1):
        def rect(c, r):
            pygame.draw.rect(self.screen, c, (x + r[0] * scale, y + r[1] * scale, r[2] * scale, r[3] * scale))
        rect((25, 28, 45), (8, 25, 18, 4))
        rect(color, (9, 12, 15, 12))
        rect((242, 207, 165), (11, 5, 11, 9))
        rect((67, 48, 63), (10, 3, 13, 5))
        rect((28, 37, 58), (11, 23, 5, 5))
        rect((28, 37, 58), (19, 23, 5, 5))
        rect((32, 40, 56), (19, 9, 2, 2))

    def sidebar(self):
        self.panel((900, 72, 204, 512))
        self.text("КОМАНДА", 917, 88, GOLD)
        for i, h in enumerate(self.party):
            y = 131 + i * 117
            self.text(("› " if i == self.ally else "") + h.name + f" · {h.level}", 915, y, h.color)
            self.text(f"HP {h.hp}/{h.max_hp}", 915, y + 27, font=self.small)
            self.bar(915, y + 51, 170, h.hp, h.max_hp, (110, 202, 148))
            self.text(f"MP {h.mp}/{h.max_mp}", 915, y + 66, MUTED, self.small)
            self.bar(915, y + 90, 170, h.mp, h.max_mp, (113, 155, 232))
        self.text(f"Монеты: {self.gold}", 915, 490, GOLD, self.small)
        self.text(f"Зелья: {self.potions}  Эфир: {self.ethers}", 915, 520, font=self.small)
        self.text(f"Осколки: {len(self.shards)}/3", 915, 550, font=self.small)

    def draw_map(self):
        region = self.region()
        floor_color = (48, 80, 66) if self.area == "village" else region["color"]
        wall_color = (34, 55, 53) if self.area == "village" else region["wall"]
        name = "Деревня Светлый Брод" if self.area == "village" else region["name"] + f" · {self.floor + 1}/{content.FLOORS}"
        self.text(name, 24, 21, GOLD)
        self.text(f"{int(self.seconds // 60):02d}:{int(self.seconds % 60):02d}", 1005, 23, MUTED, self.small)
        symbols = {"enemy": "!", "boss": "B", "chest": "C", "rune": "+", "lore": "?",
                   "spring": "~", "back": "<", "next": ">", "well": "~", "shop": "$",
                   "elder": "?", "forest": "Л", "ice": "С", "fire": "Ю", "tower": "М"}
        for y, row in enumerate(self.grid):
            for x, tile in enumerate(row):
                px, py = 20 + x * TILE, 72 + y * TILE
                color = wall_color if tile == "#" else floor_color
                pygame.draw.rect(self.screen, color, (px, py, TILE, TILE))
                if tile == "#":
                    if self.area == "forest":
                        pygame.draw.rect(self.screen, (77, 65, 53), (px + 13, py + 20, 6, 12))
                        pygame.draw.polygon(self.screen, (36 + (x % 3) * 5, 85, 68), [(px + 16, py + 1), (px + 30, py + 25), (px + 2, py + 25)])
                        pygame.draw.line(self.screen, (66, 111, 84), (px + 16, py + 4), (px + 7, py + 21), 2)
                    elif self.area == "ice":
                        pygame.draw.polygon(self.screen, (62, 99, 133), [(px + 3, py + 27), (px + 7, py + 7), (px + 22, py + 2), (px + 30, py + 27)])
                        pygame.draw.line(self.screen, (115, 163, 183), (px + 8, py + 8), (px + 21, py + 4), 2)
                    elif self.area == "fire":
                        pygame.draw.rect(self.screen, (66, 46, 51), (px + 2, py + 2, 28, 27), border_radius=5)
                        if (x + y) % 4 == 0:
                            pygame.draw.lines(self.screen, (177, 86, 54), False, [(px + 5, py + 28), (px + 16, py + 18), (px + 12, py + 9)], 2)
                    else:
                        pygame.draw.rect(self.screen, tuple(min(255, v + 12) for v in color), (px + 3, py + 3, 25, 5))
                elif (x * 7 + y * 11) % 13 == 0:
                    pygame.draw.line(self.screen, tuple(min(255, v + 10) for v in color), (px + 7, py + 24), (px + 12, py + 19), 2)
        for pos, obj in self.objects.items():
            if self.cleared(pos, obj):
                continue
            x, y = 20 + pos[0] * TILE, 72 + pos[1] * TILE
            kind = obj["kind"]
            color = (232, 127, 123) if kind in ("enemy", "boss") else GOLD
            if kind in ("spring", "well", "rune"):
                color = (127, 229, 205)
            pygame.draw.rect(self.screen, (24, 33, 47), (x + 3, y + 3, 26, 26), border_radius=6)
            self.text(symbols[kind], x + 8, y + 1, color)
        self.character(20 + self.pos[0] * TILE, 72 + self.pos[1] * TILE, self.party[0].color)
        self.sidebar()
        self.panel((20, 605, 1084, 176))
        for i, line in enumerate(["Три осколка. Три хранителя. Один свет для всей долины.",
                                  "WASD / стрелки — шаг   Enter / E — осмотреть   J — журнал",
                                  "H — выбрать героя   P — зелье   M — эфир   F5 — сохранить   Esc — меню",
                                  "Л — лес (север)   С — обсерватория (восток)   Ю — кузница (юг)   М — маяк (запад)"]):
            self.text(line, 40, 625 + i * 35, GOLD if i == 0 else MUTED, self.font if i == 0 else self.small)

    def draw_battle(self):
        self.text(self.region()["name"] + f" · раунд {self.round}", 24, 20, GOLD)
        pygame.draw.rect(self.screen, self.region()["wall"], (20, 72, 864, 310), border_radius=12)
        for i, e in enumerate(self.enemies):
            if e["hp"] <= 0:
                continue
            x = 20 + (864 - len(self.enemies) * 260) // 2 + i * 270
            color = (183, 111, 160) if self.is_boss else (127, 167, 146)
            pygame.draw.ellipse(self.screen, (20, 31, 41), (x + 17, 244, 162, 20))
            if self.area == "forest":
                pygame.draw.rect(self.screen, (103, 78, 64), (x + 60, 170, 72, 81))
                pygame.draw.polygon(self.screen, color, [(x + 5, 182), (x + 43, 149), (x + 27, 119), (x + 73, 132), (x + 95, 89), (x + 120, 132), (x + 166, 112), (x + 153, 157), (x + 188, 184), (x + 132, 213), (x + 49, 213)])
            elif self.area == "ice":
                pygame.draw.polygon(self.screen, (148, 193, 214), [(x + 5, 132), (x + 70, 165), (x + 95, 110), (x + 120, 165), (x + 188, 132), (x + 143, 228), (x + 95, 252), (x + 48, 228)])
                pygame.draw.polygon(self.screen, GOLD, [(x + 88, 186), (x + 104, 186), (x + 96, 201)])
            elif self.area == "fire":
                pygame.draw.rect(self.screen, (144, 126, 128), (x + 50, 151, 92, 82), border_radius=10)
                pygame.draw.rect(self.screen, (197, 149, 113), (x + 60, 106, 73, 64), border_radius=7)
                pygame.draw.rect(self.screen, (78, 68, 87), (x + 40, 227, 48, 28))
                pygame.draw.rect(self.screen, (78, 68, 87), (x + 104, 227, 48, 28))
                pygame.draw.rect(self.screen, (219, 135, 77), (x + 164, 146, 10, 106))
                pygame.draw.rect(self.screen, (159, 141, 134), (x + 145, 128, 49, 35))
            else:
                pygame.draw.polygon(self.screen, color, [(x + 40, 140), (x + 95, 99), (x + 150, 145), (x + 165, 250), (x + 122, 232), (x + 95, 260), (x + 62, 234), (x + 20, 250)])
            pygame.draw.rect(self.screen, GOLD, (x + 58, 160, 12, 12))
            pygame.draw.rect(self.screen, GOLD, (x + 110, 160, 12, 12))
            self.text(("› " if self.target == i else "") + e["name"], x, 280, GOLD if self.target == i else INK, self.small)
            self.bar(x, 312, 210, e["hp"], e["max_hp"], (222, 120, 139))
            self.text(f"{e['hp']}/{e['max_hp']} HP", x, 332, MUTED, self.small)
            self.text("Слабость: " + e["weakness"], x, 356, GOLD, self.small)
        for i, hero in enumerate(self.party):
            x = 490 + i * 126
            if i == self.actor:
                pygame.draw.ellipse(self.screen, (68, 84, 119), (x - 3, 505, 82, 21))
            self.character(x, 445, hero.color if hero.hp > 0 else (83, 85, 103), 2)
            self.text(hero.name, x + 7, 535, hero.color, self.small)
        self.sidebar()
        self.panel((20, 400, 420, 382))
        self.text("Ход: " + self.party[self.actor].name, 40, 414, GOLD)
        for i, action in enumerate(ACTIONS):
            if self.selection == i:
                pygame.draw.rect(self.screen, (55, 71, 103), (34, 452 + i * 42, 390, 38), border_radius=6)
            self.text(("› " if self.selection == i else "  ") + action, 44, 455 + i * 42)
        self.panel((456, 605, 648, 177))
        for i, line in enumerate(["Tab — сменить врага", "H — цель лечения: " + self.party[self.ally].name,
                                  "Каждый третий ход босса — атака по всем.", "Проверяйте HP. Защита уменьшает урон."]):
            self.text(line, 477, 624 + i * 34, MUTED, self.small)

    def draw_title(self):
        for i in range(36):
            x, y = (i * 193 + 51) % 1120, (i * 137 + 35) % 600
            pygame.draw.circle(self.screen, (86, 101, 144), (x, y), 2)
        pygame.draw.polygon(self.screen, (111, 202, 222), [(560, 115), (601, 180), (560, 245), (519, 180)])
        pygame.draw.polygon(self.screen, (195, 244, 249), [(560, 115), (560, 245), (539, 180)])
        title = "КРИСТАЛЬНЫЙ ФОНАРЬ"
        self.text(title, (1120 - self.big.size(title)[0]) // 2, 283, GOLD, self.big)
        for i, line in enumerate(["Пошаговое приключение о свете, памяти и дружбе", "N — новая игра", "Enter / F9 — продолжить", "Esc — выйти"]):
            self.text(line, (1120 - self.font.size(line)[0]) // 2, 362 + i * 53, MUTED if i == 0 else INK)
        self.text("Версия преподавателя" if self.teacher else "Учебная версия", 30, 752, MUTED, self.small)

    def draw(self):
        self.screen.fill((12, 19, 35))
        if self.state in ("title", "confirm_new"):
            self.draw_title()
        elif self.state == "battle":
            self.draw_battle()
        elif self.state == "ending":
            self.text("СВЕТ ВЕРНУЛСЯ В ДОЛИНУ", 245, 220, GOLD, self.big)
            self.text(f"Время: {int(self.seconds // 60)} мин.  Победы: {self.battles}  Осколки: 3/3", 280, 330)
            self.text("Спасибо за приключение! Esc — главное меню.", 320, 400, MUTED)
        else:
            self.draw_map()
        if self.state in ("pause", "shop", "confirm_new"):
            self.panel((220, 195, 680, 350))
            if self.state == "pause":
                lines = ["ПАУЗА", "Esc — вернуться", "S — сохранить", "Q — сохранить и в главное меню"]
            elif self.state == "confirm_new":
                lines = ["НАЧАТЬ ЗАНОВО?", "Текущее сохранение будет заменено.", "N — начать новую игру", "Esc — отмена"]
            else:
                lines = ["ЛАВКА ПУТЕШЕСТВЕННИКА"] + [("› " if self.selection == i else "  ") + line for i, line in enumerate(["Зелье (55 HP) — 15 монет", "Эфир (16 MP, вне боя) — 20 монет", "Уйти"])]
            for i, line in enumerate(lines):
                self.text(line, 250, 225 + i * 68, GOLD if i == 0 else INK)
        if self.pages:
            self.panel((20, 590, 1084, 192), (22, 30, 52))
            for i, line in enumerate(self.pages[0]):
                self.text(line, 42, 607 + i * 31)
            self.text(f"Enter / E — дальше   ·   {len(self.pages)}", 810, 754, GOLD, self.small)
        width, height = self.window.get_size()
        scale = min(width / SCREEN[0], height / SCREEN[1])
        size = (max(1, int(SCREEN[0] * scale)), max(1, int(SCREEN[1] * scale)))
        self.window.fill((9, 14, 25))
        self.window.blit(pygame.transform.smoothscale(self.screen, size),
                         ((width - size[0]) // 2, (height - size[1]) // 2))
        pygame.display.flip()

    def run(self):
        while self.running:
            dt = min(self.clock.tick(60) / 1000, 0.1)
            if self.state in ("map", "battle", "shop"):
                self.seconds += dt
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    if self.state in ("map", "shop", "pause", "ending"):
                        self.save()
                    self.running = False
                elif event.type == pygame.KEYDOWN:
                    self.keydown(event.key)
            self.move_time -= dt
            if self.state == "map" and not self.pages and self.move_time <= 0:
                keys = pygame.key.get_pressed()
                for group, delta in [((pygame.K_UP, pygame.K_w), (0, -1)),
                                     ((pygame.K_DOWN, pygame.K_s), (0, 1)),
                                     ((pygame.K_LEFT, pygame.K_a), (-1, 0)),
                                     ((pygame.K_RIGHT, pygame.K_d), (1, 0))]:
                    if any(keys[k] for k in group):
                        self.move(*delta)
                        self.move_time = 0.14
                        break
            self.draw()
        pygame.quit()


if __name__ == "__main__":
    game = Game(teacher="--teacher" in sys.argv)
    if game.teacher and "--demo" in sys.argv:
        # Отдельная песочница преподавателя для показа финального боя.
        game.save_path = ROOT / "demo_save.json"
        game.shards = ["лес", "лёд", "пламя"]
        for hero in game.party:
            game.rules.gain_experience(hero, 1800)
        game.area, game.floor = "tower", content.FLOORS - 1
        game.build_map()
        game.flags.add(game.key("rune"))
        for pos, obj in game.objects.items():
            if obj["kind"] == "enemy":
                game.flags.add(game.key(str(pos)))
        boss_pos = next(p for p, o in game.objects.items() if o["kind"] == "boss")
        game.pos = (boss_pos[0] + 1, boss_pos[1])
        game.state = "map"
        game.say("Демонстрация финала. Все задания решены, три осколка собраны. Хранитель рядом: Enter начнёт бой. Сохранение демо хранится отдельно.")
    game.run()
