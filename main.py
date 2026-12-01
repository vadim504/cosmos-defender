import random
import math
from kivy.app import App
from kivy.uix.widget import Widget
from kivy.clock import Clock
from kivy.core.window import Window
from kivy.graphics import Color, Ellipse, Rectangle, Triangle
from kivy.uix.label import Label
from kivy.uix.button import Button
from kivy.uix.boxlayout import BoxLayout
import cosmos_data as cd


class GameWidget(Widget):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.save = cd.load_save()
        self.state = "MENU"
        self.player_x = Window.width / 2
        self.player_y = Window.height * 0.16
        self.bullets = []
        self.enemies = []
        self.stars = [
            [random.randint(0, int(Window.width)), random.randint(0, int(Window.height)), random.uniform(1.5, 4.0)]
            for _ in range(45)
        ]
        self.score = 0
        self.coins_earned = 0
        self.hp = 3
        self.max_hp = 3
        self.level = 1
        self.kills = 0
        self.target_kills = 15
        self.emp_charge = 0
        self.combo = 1
        self.shoot_timer = 0.0
        self.spawn_timer = 0.0
        self.boss = None
        self.ui_layer = BoxLayout(orientation="vertical", size=Window.size, padding=20, spacing=12)
        self.add_widget(self.ui_layer)
        self.build_menu()
        Clock.schedule_interval(self.update, 1.0 / 60.0)

    def clear_ui(self):
        self.ui_layer.clear_widgets()

    def build_menu(self):
        self.state = "MENU"
        self.clear_ui()
        self.ui_layer.add_widget(Label(text="COSMOS DEFENDER", font_size="32sp", bold=True, color=(0.2, 0.9, 1, 1)))
        self.ui_layer.add_widget(
            Label(
                text=f"Монеты: {self.save.get('coins', 0)}  |  Рекорд: {self.save.get('high_score', 0)}",
                font_size="18sp",
                color=(1, 0.85, 0.2, 1),
            )
        )

        lvl = self.save.get("power_level", 1)
        cost = lvl * 50
        btn_upg = Button(
            text=f"ПРОКАЧКА ОРУЖИЯ (Ур.{lvl} -> {cost} мон.)",
            font_size="18sp",
            background_color=(0.2, 0.4, 0.8, 1),
            size_hint=(1, 0.18),
        )
        btn_upg.bind(on_release=self.buy_upgrade)
        self.ui_layer.add_widget(btn_upg)

        btn_skin = Button(
            text=f"СКИН КОРАБЛЯ: {self.save.get('skin', 'cyan').upper()}",
            font_size="18sp",
            background_color=(0.6, 0.2, 0.7, 1),
            size_hint=(1, 0.18),
        )
        btn_skin.bind(on_release=self.cycle_skin)
        self.ui_layer.add_widget(btn_skin)

        btn_play = Button(
            text="В БОЙ",
            font_size="24sp",
            background_color=(0.1, 0.7, 0.3, 1),
            size_hint=(1, 0.22),
        )
        btn_play.bind(on_release=lambda *_: self.start_game())
        self.ui_layer.add_widget(btn_play)

    def buy_upgrade(self, *_):
        coins = self.save.get("coins", 0)
        lvl = self.save.get("power_level", 1)
        cost = lvl * 50
        if coins >= cost:
            self.save["coins"] = coins - cost
            self.save["power_level"] = lvl + 1
            cd.write_save(self.save)
            self.build_menu()

    def cycle_skin(self, *_):
        skins = ["cyan", "gold", "crimson", "emerald"]
        cur = self.save.get("skin", "cyan")
        nxt = skins[(skins.index(cur) + 1) % len(skins)] if cur in skins else "cyan"
        self.save["skin"] = nxt
        cd.write_save(self.save)
        self.build_menu()

    def start_game(self):
        self.state = "PLAY"
        self.clear_ui()
        self.bullets.clear()
        self.enemies.clear()
        self.score = 0
        self.coins_earned = 0
        self.max_hp = 3 + self.save.get("hp_level", 0)
        self.hp = self.max_hp
        self.level = 1
        self.kills = 0
        self.target_kills = 15
        self.emp_charge = 0
        self.combo = 1
        self.boss = None
        self.player_x = Window.width / 2

        self.hud_label = Label(text="", font_size="16sp", size_hint=(1, 0.08))
        self.ui_layer.add_widget(self.hud_label)
        self.ui_layer.add_widget(Widget())

        btn_emp = Button(
            text="ЭМИ-ВОЛНА (0%)",
            font_size="18sp",
            size_hint=(1, 0.1),
            background_color=(0.1, 0.6, 0.9, 0.85),
        )
        btn_emp.bind(on_release=self.trigger_emp)
        self.btn_emp = btn_emp
        self.ui_layer.add_widget(btn_emp)

    def trigger_emp(self, *_):
        if self.state == "PLAY" and self.emp_charge >= 100:
            self.emp_charge = 0
            for _ in self.enemies:
                self.score += 25
                self.coins_earned += 3
                self.kills += 1
            self.enemies.clear()
            if self.boss:
                self.boss["hp"] -= 15

    def on_touch_move(self, touch):
        if self.state == "PLAY" and touch.y > Window.height * 0.12:
            self.player_x = max(35, min(Window.width - 35, touch.x))

    def on_touch_down(self, touch):
        if self.state == "PLAY" and touch.y > Window.height * 0.12:
            self.player_x = max(35, min(Window.width - 35, touch.x))
        return super().on_touch_down(touch)

    def get_skin_color(self):
        skin = self.save.get("skin", "cyan")
        return {
            "cyan": (0.2, 0.9, 1, 1),
            "gold": (1, 0.85, 0.1, 1),
            "crimson": (1, 0.25, 0.35, 1),
            "emerald": (0.2, 0.95, 0.45, 1),
        }.get(skin, (0.2, 0.9, 1, 1))

    def update(self, dt):
        self.ui_layer.size = Window.size
        self.player_y = Window.height * 0.16

        for s in self.stars:
            s[1] -= s[2]
            if s[1] < 0:
                s[1] = Window.height
                s[0] = random.randint(0, int(Window.width))

        if self.state == "PLAY":
            self.shoot_timer += dt
            fire_rate = max(0.12, 0.32 - self.save.get("power_level", 1) * 0.03)
            if self.shoot_timer >= fire_rate:
                self.shoot_timer = 0
                pwr = self.save.get("power_level", 1)
                self.bullets.append([self.player_x, self.player_y + 30, pwr])
                if pwr >= 3:
                    self.bullets.append([self.player_x - 18, self.player_y + 20, pwr])
                    self.bullets.append([self.player_x + 18, self.player_y + 20, pwr])

            self.spawn_timer += dt
            if not self.boss and self.spawn_timer >= max(0.35, 1.0 - self.level * 0.08):
                self.spawn_timer = 0
                r = random.randint(18, 30)
                hp = 1 + (self.level // 2)
                self.enemies.append({
                    "x": random.randint(40, max(45, int(Window.width - 40))),
                    "y": Window.height + 30,
                    "r": r,
                    "hp": hp,
                    "spd": random.uniform(160, 260) + self.level * 15,
                })

            for b in self.bullets[:]:
                b[1] += 620 * dt
                if b[1] > Window.height + 20:
                    self.bullets.remove(b)

            for e in self.enemies[:]:
                e["y"] -= e["spd"] * dt
                if e["y"] < -30:
                    self.enemies.remove(e)
                    self.hp -= 1
                    self.combo = 1
                    continue
                if math.hypot(e["x"] - self.player_x, e["y"] - self.player_y) < e["r"] + 24:
                    self.enemies.remove(e)
                    self.hp -= 1
                    self.combo = 1
                    continue
                for b in self.bullets[:]:
                    if math.hypot(e["x"] - b[0], e["y"] - b[1]) < e["r"] + 10:
                        if b in self.bullets:
                            self.bullets.remove(b)
                        e["hp"] -= b[2]
                        if e["hp"] <= 0:
                            if e in self.enemies:
                                self.enemies.remove(e)
                            self.kills += 1
                            self.score += 10 * self.combo
                            self.coins_earned += 2
                            self.combo = min(5, self.combo + 1)
                            self.emp_charge = min(100, self.emp_charge + 10)
                        break

            if self.kills >= self.target_kills and not self.boss:
                self.boss = {
                    "x": Window.width / 2,
                    "y": Window.height - 140,
                    "hp": 35 * self.level,
                    "max_hp": 35 * self.level,
                    "dir": 1,
                }

            if self.boss:
                self.boss["x"] += self.boss["dir"] * 140 * dt
                if self.boss["x"] < 70 or self.boss["x"] > Window.width - 70:
                    self.boss["dir"] *= -1
                for b in self.bullets[:]:
                    if abs(b[0] - self.boss["x"]) < 60 and abs(b[1] - self.boss["y"]) < 40:
                        self.bullets.remove(b)
                        self.boss["hp"] -= b[2]
                        if self.boss["hp"] <= 0:
                            self.score += 200 * self.level
                            self.coins_earned += 25 * self.level
                            self.boss = None
                            self.level += 1
                            self.kills = 0
                            self.target_kills += 10
                            break

            if self.hp <= 0:
                self.end_game()
            else:
                self.hud_label.text = (
                    f"HP: {self.hp} | Ур.{self.level} | Очки: {self.score} (x{self.combo}) | +{self.coins_earned} мон."
                )
                self.btn_emp.text = f"ЭМИ-ВОЛНА ({self.emp_charge}%)"

        self.draw()

    def end_game(self):
        self.state = "OVER"
        self.save["coins"] = self.save.get("coins", 0) + self.coins_earned
        if self.score > self.save.get("high_score", 0):
            self.save["high_score"] = self.score
        cd.write_save(self.save)
        self.clear_ui()
        self.ui_layer.add_widget(Label(text="ИГРА ОКОНЧЕНА", font_size="30sp", bold=True, color=(1, 0.3, 0.3, 1)))
        self.ui_layer.add_widget(Label(text=f"Счёт: {self.score} | Собрано монет: +{self.coins_earned}", font_size="20sp"))
        btn_back = Button(
            text="В ГЛАВНОЕ МЕНЮ",
            font_size="22sp",
            background_color=(0.2, 0.6, 0.9, 1),
            size_hint=(1, 0.2),
        )
        btn_back.bind(on_release=lambda *_: self.build_menu())
        self.ui_layer.add_widget(btn_back)

    def draw(self):
        self.canvas.before.clear()
        with self.canvas.before:
            Color(0.04, 0.05, 0.12, 1)
            Rectangle(pos=(0, 0), size=Window.size)
            Color(0.85, 0.9, 1, 0.8)
            for s in self.stars:
                Ellipse(pos=(s[0], s[1]), size=(3, 3))

            if self.state == "PLAY":
                r, g, b, a = self.get_skin_color()
                Color(r, g, b, a)
                Triangle(
                    points=[
                        self.player_x,
                        self.player_y + 34,
                        self.player_x - 24,
                        self.player_y - 20,
                        self.player_x + 24,
                        self.player_y - 20,
                    ]
                )

                Color(1, 0.9, 0.2, 1)
                for bul in self.bullets:
                    Rectangle(pos=(bul[0] - 3, bul[1]), size=(6, 16))

                Color(0.95, 0.35, 0.25, 1)
                for e in self.enemies:
                    Ellipse(pos=(e["x"] - e["r"], e["y"] - e["r"]), size=(e["r"] * 2, e["r"] * 2))

                if self.boss:
                    Color(0.85, 0.15, 0.55, 1)
                    Rectangle(pos=(self.boss["x"] - 55, self.boss["y"] - 30), size=(110, 60))


class CosmosApp(App):
    def build(self):
        return GameWidget()


if __name__ == "__main__":
    CosmosApp().run()
        
