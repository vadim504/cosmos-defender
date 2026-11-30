import pygame
import random
import math
from cosmos_data import (
    load_data, save_data, SKINS, UPGRADES_INFO,
    get_upgrade_cost, BOSSES, ACHIEVEMENTS,
    LEADERBOARD_BOTS, init_sounds
)

pygame.init()
try:
    pygame.mixer.init(frequency=22050, size=-16, channels=1, buffer=512)
except Exception:
    pass

info = pygame.display.Info()
W = info.current_w if info.current_w > 0 else 720
H = info.current_h if info.current_h > 0 else 1280
screen = pygame.display.set_mode((W, H), pygame.FULLSCREEN)
pygame.display.set_caption("Cosmos Defender v8")
clock = pygame.time.Clock()

SCALE = max(0.55, min(W / 720.0, H / 1280.0))
def sc(v):
    return max(1, int(v * SCALE))

FONT_XL = pygame.font.SysFont("sans", sc(52), bold=True)
FONT_LG = pygame.font.SysFont("sans", sc(36), bold=True)
FONT_MD = pygame.font.SysFont("sans", sc(26), bold=True)
FONT_SM = pygame.font.SysFont("sans", sc(20))

BG = (10, 12, 24)
WHITE = (245, 248, 255)
GRAY = (140, 150, 175)
PANEL = (22, 27, 48)
BORDER = (65, 85, 130)
CYAN = (0, 225, 255)
GREEN = (40, 200, 95)
RED = (235, 65, 75)
GOLD = (255, 205, 45)
ORANGE = (255, 130, 40)
PURPLE = (185, 85, 255)

SOUNDS = init_sounds()
def play_snd(name):
    s = SOUNDS.get(name)
    if s:
        try:
            s.play()
        except Exception:
            pass

data = load_data()
stars = [[random.randint(0, W), random.randint(0, H), random.uniform(0.6, 2.5)] for _ in range(75)]

# Состояния экрана
MENU, PLAY, PAUSE, SHOP, PRIZES, END = "menu", "play", "pause", "shop", "prizes", "end"
state = MENU
shop_tab = "upgrades"
selected_lvl = min(20, max(1, data.get("max_level", 1)))

# Игровые переменные
player_x = W // 2
player_y = H - sc(155)
dragging = False
drag_offset_x = 0
bullets, enemies, enemy_bullets, bonuses, particles, popups = [], [], [], [], [], []

score = 0
run_coins = 0
base_hp = 3
max_base_hp = 3
kills_in_wave = 0
wave_target = 20
boss = None
shoot_timer = 0.0
spawn_timer = 0.0
double_laser_timer = 0.0
shield_timer = 0.0
ult_charge = 0
combo = 0
shake = 0.0
win_flag = False
toast_text = ""
toast_timer = 0.0
last_tap_ms = 0

def show_toast(txt):
    global toast_text, toast_timer
    toast_text = txt
    toast_timer = 2.4

def check_achievements():
    got_any = False
    for ach in ACHIEVEMENTS:
        if ach["id"] not in data["claimed_achievements"]:
            if data.get(ach["stat"], 0) >= ach["goal"]:
                data["claimed_achievements"].append(ach["id"])
                data["coins"] += ach["reward"]
                show_toast(f"ПРИЗ: {ach['title']} +{ach['reward']}!")
                got_any = True
    if got_any:
        save_data(data)

def add_popup(x, y, text, color=WHITE):
    popups.append({"x": x, "y": y, "text": text, "color": color, "life": 0.9})

def add_boom(x, y, color, count=14):
    for _ in range(count):
        a = random.uniform(0, math.pi * 2)
        spd = random.uniform(sc(70), sc(290))
        particles.append({
            "x": x, "y": y,
            "vx": math.cos(a) * spd, "vy": math.sin(a) * spd,
            "color": color, "life": random.uniform(0.25, 0.55), "r": sc(4)
        })

def get_skin():
    sid = data.get("selected_skin", "classic")
    for s in SKINS:
        if s["id"] == sid:
            return s
    return SKINS[0]

def draw_ship(surf, x, y, skin, sc_mult=1.0):
    c1, c2 = skin["color"], skin["accent"]
    r = int(sc(28) * sc_mult)
    pts = [(x, y - r), (x - int(r * 0.85), y + r), (x, y + int(r * 0.55)), (x + int(r * 0.85), y + r)]
    pygame.draw.polygon(surf, c1, pts)
    pygame.draw.polygon(surf, WHITE, pts, 2)
    pygame.draw.polygon(surf, c2, [(x, y - int(r * 0.3)), (x - int(r * 0.32), y + int(r * 0.45)), (x + int(r * 0.32), y + int(r * 0.45))])

def make_btn(cx, cy, text, font=FONT_MD, pad_x=28, pad_y=14, min_w=0):
    ts = font.render(text, True, WHITE)
    bw = max(sc(min_w), ts.get_width() + sc(pad_x) * 2)
    bh = ts.get_height() + sc(pad_y) * 2
    return pygame.Rect(cx - bw // 2, cy - bh // 2, bw, bh)

def draw_btn(rect, text, bg, border=WHITE, font=FONT_MD):
    pygame.draw.rect(screen, bg, rect, border_radius=sc(12))
    pygame.draw.rect(screen, border, rect, 2, border_radius=sc(12))
    ts = font.render(text, True, WHITE)
    screen.blit(ts, ts.get_rect(center=rect.center))

def start_level(lvl):
    global state, player_x, bullets, enemies, enemy_bullets, bonuses, particles, popups
    global score, run_coins, base_hp, max_base_hp, kills_in_wave, wave_target, boss
    global shoot_timer, spawn_timer, double_laser_timer, shield_timer, ult_charge, combo, shake, win_flag
    player_x = W // 2
    bullets, enemies, enemy_bullets, bonuses, particles, popups = [], [], [], [], [], []
    score = 0
    run_coins = 0
    max_base_hp = data["upgrades"].get("shield", 3)
    base_hp = max_base_hp
    kills_in_wave = 0
    shoot_timer = 0.0
    spawn_timer = 0.4
    double_laser_timer = 0.0
    shield_timer = 0.0
    ult_charge = 0
    combo = 0
    shake = 0.0
    win_flag = False
    if lvl in BOSSES:
        b = BOSSES[lvl]
        boss = {
            "name": b["name"], "hp": b["hp"], "max_hp": b["hp"],
            "color": b["color"], "pattern": b["pattern"],
            "x": W // 2, "y": sc(170), "vx": sc(130 + lvl * 6),
            "cd": 1.15, "flash": 0.0
        }
        wave_target = 1
    else:
        boss = None
        wave_target = 18 + lvl * 2
    state = PLAY

def trigger_ult():
    global ult_charge, shake, kills_in_wave, score, run_coins
    if ult_charge < 100:
        return
    ult_charge = 0
    shake = 0.45
    play_snd("ult")
    add_popup(W // 2, H // 2, "ЭМИ-ВОЛНА!", CYAN)
    enemy_bullets.clear()
    for e in enemies[:]:
        add_boom(e["x"], e["y"], CYAN, 16)
        kills_in_wave += 1
        data["total_kills"] += 1
        score += 25
        run_coins += 3
        enemies.remove(e)
    if boss:
        dmg = 90 + data["upgrades"]["power"] * 25
        boss["hp"] -= dmg
        boss["flash"] = 0.15
        add_popup(boss["x"], boss["y"], f"-{dmg}", CYAN)

def finish_battle(won):
    global state, win_flag, selected_lvl
    win_flag = won
    data["coins"] += run_coins
    if score > data["high_score"]:
        data["high_score"] = score
    if won:
        if selected_lvl >= data["max_level"] and selected_lvl < 20:
            data["max_level"] = selected_lvl + 1
        if boss is not None:
            data["bosses_killed"] = data.get("bosses_killed", 0) + 1
    save_data(data)
    check_achievements()
    state = END

def get_ui():
    ui = {}
    ui["exit"] = make_btn(W - sc(85), sc(55), "ВЫХОД", FONT_SM, 16, 10)
    ui["lvl_prev"] = make_btn(W // 2 - sc(230), int(H * 0.52), "<", FONT_LG, 20, 10)
    ui["lvl_next"] = make_btn(W // 2 + sc(230), int(H * 0.52), ">", FONT_LG, 20, 10)
    ui["play"] = make_btn(W // 2, int(H * 0.64), "В БОЙ", FONT_LG, 45, 16, 260)
    ui["shop"] = make_btn(W // 2, int(H * 0.75), "АНГАР И СКИНЫ", FONT_MD, 30, 14, 280)
    ui["prizes"] = make_btn(W // 2, int(H * 0.85), "ПРИЗЫ И РЕЙТИНГ", FONT_MD, 30, 14, 280)
    ui["back"] = make_btn(sc(95), sc(55), "НАЗАД", FONT_SM, 18, 10)
    ui["tab_upg"] = make_btn(W // 2 - sc(130), sc(145), "ПРОКАЧКА", FONT_SM, 22, 10)
    ui["tab_skin"] = make_btn(W // 2 + sc(130), sc(145), "СКИНЫ", FONT_SM, 28, 10)
    ui["pause"] = make_btn(W - sc(55), sc(52), "||", FONT_MD, 16, 8)
    ui["ult"] = make_btn(W // 2, H - sc(52), f"ЭМИ-ВОЛНА {ult_charge}%", FONT_SM, 24, 10, 220)
    ui["resume"] = make_btn(W // 2, int(H * 0.48), "ПРОДОЛЖИТЬ", FONT_MD, 30, 14, 250)
    ui["to_menu"] = make_btn(W // 2, int(H * 0.60), "В МЕНЮ", FONT_MD, 30, 14, 250)
    ui["end_act"] = make_btn(W // 2, int(H * 0.62), "ДАЛЬШЕ" if win_flag else "ЕЩЁ РАЗ", FONT_LG, 36, 15, 250)
    ui["end_menu"] = make_btn(W // 2, int(H * 0.74), "ГЛАВНОЕ МЕНЮ", FONT_MD, 28, 14, 250)
    return ui

def to_px(ev):
    if ev.type in (pygame.FINGERDOWN, pygame.FINGERMOTION, pygame.FINGERUP):
        return int(ev.x * W), int(ev.y * H)
    if hasattr(ev, "pos"):
        return ev.pos
    return None

running = True
while running:
    dt = min(0.05, clock.tick(60) / 1000.0)
    now_ms = pygame.time.get_ticks()
    ui = get_ui()

    if toast_timer > 0:
        toast_timer -= dt

    for ev in pygame.event.get():
        if ev.type == pygame.QUIT:
            running = False

        if ev.type in (pygame.MOUSEBUTTONDOWN, pygame.FINGERDOWN):
            pos = to_px(ev)
            if not pos:
                continue
            px, py = pos

            if state == PLAY:
                if ui["pause"].collidepoint(px, py):
                    state = PAUSE
                    continue
                if ult_charge >= 100 and ui["ult"].collidepoint(px, py):
                    trigger_ult()
                    continue
                if now_ms - last_tap_ms < 260 and ult_charge >= 100:
                    trigger_ult()
                last_tap_ms = now_ms
                dragging = True
                drag_offset_x = player_x - px
                continue

            if now_ms - last_tap_ms < 150:
                continue
            last_tap_ms = now_ms

            if state == MENU:
                if ui["exit"].collidepoint(px, py):
                    running = False
                elif ui["lvl_prev"].collidepoint(px, py):
                    selected_lvl = 20 if selected_lvl <= 1 else selected_lvl - 1
                elif ui["lvl_next"].collidepoint(px, py):
                    selected_lvl = 1 if selected_lvl >= 20 else selected_lvl + 1
                elif ui["play"].collidepoint(px, py):
                    start_level(selected_lvl)
                elif ui["shop"].collidepoint(px, py):
                    state = SHOP
                elif ui["prizes"].collidepoint(px, py):
                    check_achievements()
                    state = PRIZES

            elif state == PAUSE:
                if ui["resume"].collidepoint(px, py):
                    state = PLAY
                elif ui["to_menu"].collidepoint(px, py):
                    state = MENU

            elif state == SHOP:
                if ui["back"].collidepoint(px, py):
                    state = MENU
                elif ui["tab_upg"].collidepoint(px, py):
                    shop_tab = "upgrades"
                elif ui["tab_skin"].collidepoint(px, py):
                    shop_tab = "skins"
                elif shop_tab == "upgrades":
                    for i, upg in enumerate(UPGRADES_INFO):
                        row_y = sc(240) + i * sc(150)
                        btn_r = pygame.Rect(W - sc(220), row_y - sc(24), sc(185), sc(52))
                        cur = data["upgrades"][upg["key"]]
                        cost = get_upgrade_cost(upg["key"], cur)
                        if btn_r.collidepoint(px, py) and cost is not None:
                            if data["coins"] >= cost:
                                data["coins"] -= cost
                                data["upgrades"][upg["key"]] = cur + 1
                                save_data(data)
                                play_snd("coin")
                                show_toast(f"{upg['name']} -> Ур.{cur + 1}!")
                            else:
                                show_toast("Не хватает монет!")
                elif shop_tab == "skins":
                    for i, sk in enumerate(SKINS):
                        row_y = sc(220) + i * sc(125)
                        btn_r = pygame.Rect(W - sc(220), row_y - sc(24), sc(185), sc(52))
                        if btn_r.collidepoint(px, py):
                            if sk["id"] in data["unlocked_skins"]:
                                data["selected_skin"] = sk["id"]
                                save_data(data)
                                play_snd("coin")
                            elif data["coins"] >= sk["price"]:
                                data["coins"] -= sk["price"]
                                data["unlocked_skins"].append(sk["id"])
                                data["selected_skin"] = sk["id"]
                                save_data(data)
                                play_snd("coin")
                                show_toast(f"Куплен скин: {sk['name']}!")
                            else:
                                show_toast("Не хватает монет!")

            elif state == PRIZES:
                if ui["back"].collidepoint(px, py):
                    state = MENU

            elif state == END:
                if ui["end_act"].collidepoint(px, py):
                    if win_flag and selected_lvl < 20:
                        selected_lvl += 1
                    start_level(selected_lvl)
                elif ui["end_menu"].collidepoint(px, py):
                    state = MENU

        elif ev.type in (pygame.MOUSEMOTION, pygame.FINGERMOTION) and dragging and state == PLAY:
            pos = to_px(ev)
            if pos:
                player_x = max(sc(38), min(W - sc(38), pos[0] + drag_offset_x))

        elif ev.type in (pygame.MOUSEBUTTONUP, pygame.FINGERUP):
            dragging = False

    # Фон звёзд
    for st in stars:
        st[1] += st[2] * (2.2 if state == PLAY else 0.7)
        if st[1] > H:
            st[1] = 0
            st[0] = random.randint(0, W)

    # Логика боя
    if state == PLAY:
        if shake > 0:
            shake = max(0.0, shake - dt)
        if double_laser_timer > 0:
            double_laser_timer -= dt
        if shield_timer > 0:
            shield_timer -= dt

        # Автострельба
        spd_lvl = data["upgrades"]["speed"]
        fire_cd = max(0.11, 0.34 - (spd_lvl - 1) * 0.05)
        shoot_timer -= dt
        if shoot_timer <= 0:
            shoot_timer = fire_cd
            multi = data["upgrades"]["multi"] + (1 if double_laser_timer > 0 else 0)
            dmg = data["upgrades"]["power"]
            angles = [0] if multi == 1 else ([-6, 6] if multi == 2 else ([-15, 0, 15] if multi == 3 else ([-24, -8, 8, 24] if multi == 4 else [-36, -18, 0, 18, 36])))
            b_col = CYAN if dmg == 1 else (GREEN if dmg == 2 else (GOLD if dmg == 3 else PURPLE))
            for deg in angles:
                rad = math.radians(deg)
                bullets.append({
                    "x": player_x, "y": player_y - sc(25),
                    "vx": math.sin(rad) * sc(780), "vy": -math.cos(rad) * sc(780),
                    "dmg": dmg, "color": b_col
                })
            play_snd("shoot")

        # Спавн метеоритов
        if boss is None:
            spawn_timer -= dt
            if spawn_timer <= 0 and (kills_in_wave + len(enemies)) < wave_target:
                spawn_timer = max(0.35, 1.15 - selected_lvl * 0.035)
                hp_val = 1 + (selected_lvl // 6) + (1 if random.random() < 0.25 and selected_lvl > 3 else 0)
                r_val = sc(24 + hp_val * 5)
                enemies.append({
                    "x": random.randint(r_val + 10, W - r_val - 10), "y": -r_val,
                    "vy": sc(135 + selected_lvl * 12 + random.randint(0, 45)),
                    "r": r_val, "hp": hp_val, "max_hp": hp_val, "flash": 0.0
                })
        else:
            # Логика босса
            if boss["flash"] > 0:
                boss["flash"] -= dt
            boss["x"] += boss["vx"] * dt
            if boss["x"] < sc(90) or boss["x"] > W - sc(90):
                boss["vx"] *= -1
            boss["cd"] -= dt
            if boss["cd"] <= 0:
                boss["cd"] = max(0.65, 1.35 - boss["pattern"] * 0.14)
                shots = [-20, 0, 20] if boss["pattern"] >= 2 else [0]
                if boss["pattern"] >= 4:
                    shots = [-30, -12, 12, 30]
                for deg in shots:
                    rad = math.radians(deg)
                    enemy_bullets.append({
                        "x": boss["x"], "y": boss["y"] + sc(45),
                        "vx": math.sin(rad) * sc(310), "vy": math.cos(rad) * sc(310)
                    })

        # Движение пуль игрока
        for b in bullets[:]:
            b["x"] += b["vx"] * dt
            b["y"] += b["vy"] * dt
            if b["y"] < -20 or b["x"] < -20 or b["x"] > W + 20:
                bullets.remove(b)
                continue
            hit = False
            for e in enemies[:]:
                if math.hypot(b["x"] - e["x"], b["y"] - e["y"]) < e["r"] + sc(8):
                    e["hp"] -= b["dmg"]
                    e["flash"] = 0.1
                    hit = True
                    if e["hp"] <= 0:
                        add_boom(e["x"], e["y"], ORANGE, 12)
                        play_snd("boom")
                        shake = max(shake, 0.12)
                        combo += 1
                        mult = min(5, 1 + combo // 5)
                        gain_pts = 15 * mult
                        gain_c = (2 + selected_lvl // 4) * mult
                        score += gain_pts
                        run_coins += gain_c
                        kills_in_wave += 1
                        data["total_kills"] += 1
                        ult_charge = min(100, ult_charge + 8)
                        add_popup(e["x"], e["y"], f"+{gain_c}$" + (f" x{mult}" if mult > 1 else ""), GOLD)
                        if random.random() < 0.14:
                            bonuses.append({"x": e["x"], "y": e["y"], "type": random.choice(["double", "shield", "heal"])})
                        enemies.remove(e)
                    else:
                        play_snd("hit")
                    break
            if not hit and boss:
                if math.hypot(b["x"] - boss["x"], b["y"] - boss["y"]) < sc(68):
                    boss["hp"] -= b["dmg"]
                    boss["flash"] = 0.08
                    ult_charge = min(100, ult_charge + 3)
                    play_snd("hit")
                    hit = True
            if hit and b in bullets:
                bullets.remove(b)

        # Движение врагов и проверка линии обороны
        defense_y = H - sc(95)
        for e in enemies[:]:
            if e["flash"] > 0:
                e["flash"] -= dt
            e["y"] += e["vy"] * dt
            if math.hypot(e["x"] - player_x, e["y"] - player_y) < e["r"] + sc(22):
                add_boom(e["x"], e["y"], RED, 16)
                enemies.remove(e)
                if shield_timer <= 0:
                    base_hp -= 1
                    combo = 0
                    shake = 0.28
                    add_popup(player_x, player_y - sc(30), "-1 HP!", RED)
            elif e["y"] + e["r"] >= defense_y:
                add_boom(e["x"], defense_y, RED, 14)
                enemies.remove(e)
                base_hp -= 1
                combo = 0
                shake = 0.25
                add_popup(e["x"], defense_y - sc(20), "ПРОРЫВ! -1 HP", RED)

        # Пули босса
        for eb in enemy_bullets[:]:
            eb["x"] += eb["vx"] * dt
            eb["y"] += eb["vy"] * dt
            if eb["y"] > H + 20:
                enemy_bullets.remove(eb)
            elif math.hypot(eb["x"] - player_x, eb["y"] - player_y) < sc(24):
                enemy_bullets.remove(eb)
                if shield_timer <= 0:
                    base_hp -= 1
                    combo = 0
                    shake = 0.25
                    add_popup(player_x, player_y - sc(30), "-1 HP!", RED)

        # Бонусы
        for bn in bonuses[:]:
            bn["y"] += sc(190) * dt
            if bn["y"] > H + 20:
                bonuses.remove(bn)
            elif math.hypot(bn["x"] - player_x, bn["y"] - player_y) < sc(40):
                play_snd("coin")
                if bn["type"] == "double":
                    double_laser_timer = 7.0
                    add_popup(player_x, player_y - sc(40), "ДВОЙНОЙ ЛАЗЕР!", CYAN)
                elif bn["type"] == "shield":
                    shield_timer = 6.0
                    add_popup(player_x, player_y - sc(40), "ЭНЕРГОЩИТ!", GREEN)
                else:
                    base_hp = min(max_base_hp, base_hp + 1)
                    add_popup(player_x, player_y - sc(40), "+1 ЖИЗНЬ БАЗЫ!", GOLD)
                bonuses.remove(bn)

        # Проверка победы/поражения
        if base_hp <= 0:
            play_snd("boom")
            finish_battle(False)
        elif boss is not None and boss["hp"] <= 0:
            add_boom(boss["x"], boss["y"], GOLD, 45)
            play_snd("boom")
            score += 500 * (selected_lvl // 5)
            run_coins += 120 * (selected_lvl // 5)
            finish_battle(True)
        elif boss is None and kills_in_wave >= wave_target and not enemies:
            run_coins += 25 + selected_lvl * 5
            finish_battle(True)

    # Частицы и всплывающий текст
    for p in particles[:]:
        p["x"] += p["vx"] * dt
        p["y"] += p["vy"] * dt
        p["life"] -= dt
        if p["life"] <= 0:
            particles.remove(p)
    for pp in popups[:]:
        pp["y"] -= sc(45) * dt
        pp["life"] -= dt
        if pp["life"] <= 0:
            popups.remove(pp)

    # --- ОТРИСОВКА ---
    ox = random.randint(-sc(7), sc(7)) if shake > 0 else 0
    oy = random.randint(-sc(7), sc(7)) if shake > 0 else 0
    screen.fill(BG)
    for st in stars:
        pygame.draw.circle(screen, (190, 205, 235), (int(st[0] + ox), int(st[1] + oy)), int(st[2]))

    if state == MENU:
        draw_btn(ui["exit"], "ВЫХОД", RED, WHITE, FONT_SM)
        t1 = FONT_XL.render("COSMOS DEFENDER", True, CYAN)
        screen.blit(t1, t1.get_rect(center=(W // 2, int(H * 0.17))))
        t2 = FONT_MD.render(f"Монеты: {data['coins']}   |   Рекорд: {data['high_score']}", True, GOLD)
        screen.blit(t2, t2.get_rect(center=(W // 2, int(H * 0.24))))
        draw_ship(screen, W // 2, int(H * 0.37), get_skin(), 1.55)

        draw_btn(ui["lvl_prev"], "<", (45, 95, 185), CYAN, FONT_LG)
        draw_btn(ui["lvl_next"], ">", (45, 95, 185), CYAN, FONT_LG)
        lvl_txt = f"Уровень {selected_lvl}/20 (БОСС!)" if selected_lvl in BOSSES else f"Уровень {selected_lvl}/20"
        t3 = FONT_MD.render(lvl_txt, True, GOLD if selected_lvl in BOSSES else WHITE)
        screen.blit(t3, t3.get_rect(center=(W // 2, int(H * 0.52))))

        draw_btn(ui["play"], "В БОЙ", GREEN, WHITE, FONT_LG)
        draw_btn(ui["shop"], "АНГАР И СКИНЫ", (45, 105, 210), WHITE, FONT_MD)
        draw_btn(ui["prizes"], "ПРИЗЫ И РЕЙТИНГ", PANEL, GOLD, FONT_MD)

    elif state in (PLAY, PAUSE):
        defense_y = H - sc(95)
        pygame.draw.line(screen, RED, (0, defense_y), (W, defense_y), 3)

        for bn in bonuses:
            col = CYAN if bn["type"] == "double" else (GREEN if bn["type"] == "shield" else GOLD)
            lbl = "2X" if bn["type"] == "double" else ("Щ" if bn["type"] == "shield" else "+1")
            pygame.draw.circle(screen, col, (int(bn["x"] + ox), int(bn["y"] + oy)), sc(18))
            ts = FONT_SM.render(lbl, True, BG)
            screen.blit(ts, ts.get_rect(center=(int(bn["x"] + ox), int(bn["y"] + oy))))

        for b in bullets:
            pygame.draw.rect(screen, b["color"], (int(b["x"] - sc(3) + ox), int(b["y"] - sc(12) + oy), sc(6), sc(22)), border_radius=3)
        for eb in enemy_bullets:
            pygame.draw.circle(screen, RED, (int(eb["x"] + ox), int(eb["y"] + oy)), sc(8))

        for e in enemies:
            col = WHITE if e["flash"] > 0 else (155, 115, 95)
            pygame.draw.circle(screen, col, (int(e["x"] + ox), int(e["y"] + oy)), e["r"])
            pygame.draw.circle(screen, ORANGE, (int(e["x"] + ox), int(e["y"] + oy)), e["r"], 2)
            if e["max_hp"] > 1:
                ht = FONT_SM.render(str(e["hp"]), True, WHITE)
                screen.blit(ht, ht.get_rect(center=(int(e["x"] + ox), int(e["y"] + oy))))

        if boss:
            bcol = WHITE if boss["flash"] > 0 else boss["color"]
            pygame.draw.circle(screen, bcol, (int(boss["x"] + ox), int(boss["y"] + oy)), sc(65))
            pygame.draw.circle(screen, GOLD, (int(boss["x"] + ox), int(boss["y"] + oy)), sc(65), 4)
            bw = int(W * 0.65)
            bx = (W - bw) // 2
            pygame.draw.rect(screen, PANEL, (bx, sc(92), bw, sc(18)), border_radius=6)
            fill_w = max(0, int(bw * (boss["hp"] / boss["max_hp"])))
            pygame.draw.rect(screen, RED, (bx, sc(92), fill_w, sc(18)), border_radius=6)
            bt = FONT_SM.render(f"{boss['name']}: {max(0, boss['hp'])} HP", True, WHITE)
            screen.blit(bt, bt.get_rect(center=(W // 2, sc(74))))

        draw_ship(screen, int(player_x + ox), int(player_y + oy), get_skin(), 1.0)
        if shield_timer > 0:
            pygame.draw.circle(screen, GREEN, (int(player_x + ox), int(player_y + oy)), sc(42), 3)

        for p in particles:
            pygame.draw.circle(screen, p["color"], (int(p["x"] + ox), int(p["y"] + oy)), p["r"])
        for pp in popups:
            pt = FONT_SM.render(pp["text"], True, pp["color"])
            screen.blit(pt, pt.get_rect(center=(int(pp["x"]), int(pp["y"]))))

        # Верхняя панель HUD
        hud1 = FONT_SM.render(f"База: {'♥' * max(0, base_hp)}  |  Очки: {score}  |  +{run_coins}$", True, WHITE)
        screen.blit(hud1, (sc(18), sc(22)))
        prog = "БОСС" if boss else f"Волна: {kills_in_wave}/{wave_target}"
        hud2 = FONT_SM.render(f"Ур.{selected_lvl} ({prog})" + (f"  Комбо x{min(5, 1 + combo // 5)}" if combo >= 5 else ""), True, GOLD)
        screen.blit(hud2, (sc(18), sc(50)))
        draw_btn(ui["pause"], "||", PANEL, CYAN, FONT_SM)

        # Кнопка ЭМИ-Ульты внизу
        u_col = CYAN if ult_charge >= 100 else PANEL
        draw_btn(ui["ult"], f"ЭМИ-ВОЛНА {ult_charge}%" if ult_charge < 100 else "ЗАПУСТИТЬ ЭМИ-ВОЛНУ!", u_col, WHITE, FONT_SM)

        if state == PAUSE:
            ov = pygame.Surface((W, H), pygame.SRCALPHA)
            ov.fill((0, 0, 0, 175))
            screen.blit(ov, (0, 0))
            pt = FONT_XL.render("ПАУЗА", True, CYAN)
            screen.blit(pt, pt.get_rect(center=(W // 2, int(H * 0.34))))
            draw_btn(ui["resume"], "ПРОДОЛЖИТЬ", GREEN, WHITE, FONT_MD)
            draw_btn(ui["to_menu"], "В МЕНЮ", RED, WHITE, FONT_MD)

    elif state == SHOP:
        draw_btn(ui["back"], "НАЗАД", PANEL, WHITE, FONT_SM)
        ct = FONT_MD.render(f"Монеты: {data['coins']}", True, GOLD)
        screen.blit(ct, ct.get_rect(topright=(W - sc(25), sc(42))))
        draw_btn(ui["tab_upg"], "ПРОКАЧКА", GREEN if shop_tab == "upgrades" else PANEL, WHITE, FONT_SM)
        draw_btn(ui["tab_skin"], "СКИНЫ", GREEN if shop_tab == "skins" else PANEL, WHITE, FONT_SM)

        if shop_tab == "upgrades":
            for i, upg in enumerate(UPGRADES_INFO):
                row_y = sc(240) + i * sc(150)
                cur = data["upgrades"][upg["key"]]
                cost = get_upgrade_cost(upg["key"], cur)
                pygame.draw.rect(screen, PANEL, (sc(24), row_y - sc(45), W - sc(48), sc(110)), border_radius=12)
                nt = FONT_MD.render(f"{upg['name']} (Ур.{cur}/{upg['max']})", True, WHITE)
                screen.blit(nt, (sc(42), row_y - sc(28)))
                btn_r = pygame.Rect(W - sc(220), row_y - sc(24), sc(185), sc(52))
                draw_btn(btn_r, "МАКС." if cost is None else f"{cost} $", GRAY if cost is None else GREEN, WHITE, FONT_SM)
        else:
            for i, sk in enumerate(SKINS):
                row_y = sc(220) + i * sc(125)
                pygame.draw.rect(screen, PANEL, (sc(24), row_y - sc(40), W - sc(48), sc(102)), border_radius=12)
                draw_ship(screen, sc(75), row_y + sc(8), sk, 0.85)
                nt = FONT_MD.render(sk["name"], True, WHITE)
                screen.blit(nt, (sc(130), row_y - sc(12)))
                btn_r = pygame.Rect(W - sc(220), row_y - sc(24), sc(185), sc(52))
                if data["selected_skin"] == sk["id"]:
                    draw_btn(btn_r, "ВЫБРАНО", CYAN, WHITE, FONT_SM)
                elif sk["id"] in data["unlocked_skins"]:
                    draw_btn(btn_r, "НАДЕТЬ", (55, 115, 215), WHITE, FONT_SM)
                else:
                    draw_btn(btn_r, f"{sk['price']} $", GOLD, WHITE, FONT_SM)

    elif state == PRIZES:
        draw_btn(ui["back"], "НАЗАД", PANEL, WHITE, FONT_SM)
        t_p = FONT_LG.render("ПРИЗЫ И РЕЙТИНГ", True, GOLD)
        screen.blit(t_p, t_p.get_rect(center=(W // 2, sc(115))))

        for i, ach in enumerate(ACHIEVEMENTS):
            ay = sc(175) + i * sc(72)
            done = ach["id"] in data["claimed_achievements"]
            pygame.draw.rect(screen, PANEL, (sc(24), ay, W - sc(48), sc(58)), border_radius=10)
            cur_v = min(ach["goal"], data.get(ach["stat"], 0))
            st_txt = "ПОЛУЧЕНО!" if done else f"{cur_v}/{ach['goal']} (+{ach['reward']}$)"
            at = FONT_SM.render(f"{ach['title']}  —  {st_txt}", True, GREEN if done else WHITE)
            screen.blit(at, (sc(40), ay + sc(17)))

        ly = sc(635)
        lt = FONT_MD.render("ТАБЛИЦА ЛИДЕРОВ:", True, CYAN)
        screen.blit(lt, (sc(30), ly))
        board = sorted(LEADERBOARD_BOTS + [("ВЫ (Вадим)", data["high_score"])], key=lambda x: x[1], reverse=True)
        for idx, (pname, pscore) in enumerate(board[:7]):
            ry = ly + sc(45) + idx * sc(52)
            is_me = "Вадим" in pname
            rt = FONT_SM.render(f"#{idx + 1}  {pname}  —  {pscore} оч.", True, GOLD if is_me else WHITE)
            screen.blit(rt, (sc(42), ry))

    elif state == END:
        title = "УРОВЕНЬ ПРОЙДЕН!" if win_flag else "БАЗА ПРОБИТА!"
        t_e = FONT_XL.render(title, True, GREEN if win_flag else RED)
        screen.blit(t_e, t_e.get_rect(center=(W // 2, int(H * 0.28))))
        s_e = FONT_MD.render(f"Очки: {score}   |   Заработано: +{run_coins} монет", True, GOLD)
        screen.blit(s_e, s_e.get_rect(center=(W // 2, int(H * 0.38))))
        r_e = FONT_SM.render(f"Лучший рекорд: {data['high_score']}   |   Всего монет: {data['coins']}", True, WHITE)
        screen.blit(r_e, r_e.get_rect(center=(W // 2, int(H * 0.45))))
        draw_btn(ui["end_act"], "ДАЛЬШЕ" if win_flag else "ЕЩЁ РАЗ", GREEN, WHITE, FONT_LG)
        draw_btn(ui["end_menu"], "ГЛАВНОЕ МЕНЮ", PANEL, WHITE, FONT_MD)

    if toast_timer > 0:
        tr = make_btn(W // 2, sc(115), toast_text, FONT_SM, 24, 10)
        draw_btn(tr, toast_text, (25, 145, 85), GOLD, FONT_SM)

    pygame.display.flip()

pygame.quit()
