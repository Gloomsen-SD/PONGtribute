import pygame
import array
import math
import random
import sys

# Initialization (Stereo 44.1 kHz for maximum Windows compatibility)
pygame.mixer.pre_init(frequency=44100, size=-16, channels=2, buffer=512)
pygame.init()

try:
    if not pygame.mixer.get_init():
        pygame.mixer.init(frequency=44100, size=-16, channels=2, buffer=512)
except pygame.error:
    pass

# Constants
REF_HEIGHT = 600.0
DEFAULT_WIDTH, DEFAULT_HEIGHT = 800, 600
FPS = 60
WHITE = (255, 255, 255)
GRAY = (150, 150, 150)
DARK_GRAY = (45, 45, 45)
BLACK = (0, 0, 0)
YELLOW_ACCENT = (255, 220, 100)

WINNING_SCORE = 11

# Display, Layout, and Audio State
is_fullscreen = False
wide_playfield = False
sound_on = True


def create_retro_icon():
    """Generates a 32x32 PONG window icon without requiring an external image file."""
    icon_surface = pygame.Surface((32, 32))
    icon_surface.fill(BLACK)
    # Left paddle, right paddle, and ball
    pygame.draw.rect(icon_surface, WHITE, (3, 7, 3, 12))
    pygame.draw.rect(icon_surface, WHITE, (26, 13, 3, 12))
    pygame.draw.rect(icon_surface, WHITE, (14, 14, 4, 4))
    return icon_surface


# Set window icon BEFORE set_mode()
pygame.display.set_icon(create_retro_icon())
screen = pygame.display.set_mode((DEFAULT_WIDTH, DEFAULT_HEIGHT))
pygame.display.set_caption("PONG Tribute")
clock = pygame.time.Clock()


def calculate_layout(win_width, win_height, full_width):
    if full_width:
        field_height = win_height
        field_width = win_width
        ref_width = REF_HEIGHT * (win_width / max(1, win_height))
    else:
        field_height = win_height
        field_width = int(field_height * (4 / 3))
        if field_width > win_width:
            field_width = win_width
            field_height = int(field_width * (3 / 4))
        ref_width = 800.0

    offset_x = (win_width - field_width) // 2
    offset_y = (win_height - field_height) // 2
    scale = field_height / REF_HEIGHT

    return {
        "win_w": win_width,
        "win_h": win_height,
        "field_x": offset_x,
        "field_y": offset_y,
        "field_w": field_width,
        "field_h": field_height,
        "ref_w": ref_width,
        "scale": scale
    }


layout = calculate_layout(DEFAULT_WIDTH, DEFAULT_HEIGHT, wide_playfield)


def load_fonts(scale):
    f_large = pygame.font.SysFont("monospace", max(24, int(52 * scale)), bold=True)
    f_medium = pygame.font.SysFont("monospace", max(14, int(23 * scale)), bold=True)
    f_small = pygame.font.SysFont("monospace", max(12, int(17 * scale)))
    return f_large, f_medium, f_small


font_large, font_medium, font_small = load_fonts(layout["scale"])


class SoundWrapper:
    def __init__(self, pygame_sound=None, freq=440, duration=50):
        self.pygame_sound = pygame_sound
        self.freq = int(freq)
        self.duration = int(duration)

    def play(self):
        if not sound_on:
            return
        if self.pygame_sound is not None:
            self.pygame_sound.play()
        else:
            try:
                import winsound
                winsound.Beep(self.freq, self.duration)
            except Exception:
                pass


def create_tone(frequency, duration_ms, volume=0.5):
    if not pygame.mixer.get_init():
        return SoundWrapper(None, frequency, duration_ms)

    sample_rate, fmt, channels = pygame.mixer.get_init()
    n_samples = int(sample_rate * (duration_ms / 1000.0))
    amplitude = int(volume * 32767)

    buf = array.array('h')
    for i in range(n_samples):
        t = i / sample_rate
        envelope = 1.0
        if i < 200:
            envelope = i / 200.0
        elif i > n_samples - 200:
            envelope = (n_samples - i) / 200.0

        val = int((amplitude if math.sin(2 * math.pi * frequency * t) >= 0 else -amplitude) * envelope)
        for _ in range(channels):
            buf.append(val)

    snd = pygame.mixer.Sound(buffer=buf)
    snd.set_volume(1.0)
    return SoundWrapper(snd, frequency, duration_ms)


sound_paddle = create_tone(480, 60)
sound_wall = create_tone(240, 50)
sound_score = create_tone(160, 260)


class Paddle:
    def __init__(self, ref_x, ref_y, ref_height=90, min_y=0, max_y=REF_HEIGHT, side="left", edge_margin=30.0, midfield_factor=None, owner=1):
        self.ref_x = float(ref_x)
        self.ref_y = float(ref_y)
        self.ref_width = 12.0
        self.ref_height = float(ref_height)
        self.min_y = float(min_y)
        self.max_y = float(max_y)
        self.side = side
        self.edge_margin = float(edge_margin)
        self.midfield_factor = midfield_factor
        self.owner = owner
        self.wheel_momentum = 0.0

    def adjust_x_to_width(self, ref_w):
        if self.midfield_factor is not None:
            if self.side == "left":
                self.ref_x = ref_w * self.midfield_factor
            else:
                self.ref_x = ref_w * (1.0 - self.midfield_factor) - self.ref_width
        else:
            if self.side == "left":
                self.ref_x = self.edge_margin
            else:
                self.ref_x = ref_w - self.edge_margin - self.ref_width

    @property
    def rect(self):
        return pygame.Rect(
            round(self.ref_x),
            round(self.ref_y),
            round(self.ref_width),
            round(self.ref_height)
        )

    def move_keyboard(self, up, down, speed=7.0):
        if up:
            self.ref_y -= speed
        if down:
            self.ref_y += speed
        self._clamp_position()

    def add_wheel_impulse(self, scroll_y):
        if (scroll_y > 0 and self.wheel_momentum < 0) or (scroll_y < 0 and self.wheel_momentum > 0):
            self.wheel_momentum = 0.0
        self.wheel_momentum += scroll_y * (55.0 * 0.45)

    def update_wheel(self):
        if abs(self.wheel_momentum) > 0.1:
            self.ref_y -= self.wheel_momentum
            self.wheel_momentum *= 0.72
            self._clamp_position()
        else:
            self.wheel_momentum = 0.0

    def move_computer_target(self, target_y, speed):
        center = self.ref_y + self.ref_height / 2
        if center < target_y - 10:
            self.ref_y += speed
        elif center > target_y + 10:
            self.ref_y -= speed
        self._clamp_position()

    def _clamp_position(self):
        self.ref_y = max(self.min_y, min(self.max_y - self.ref_height, self.ref_y))

    def draw(self, lay, color=WHITE):
        s = lay["scale"]
        screen_rect = pygame.Rect(
            lay["field_x"] + round(self.ref_x * s),
            lay["field_y"] + round(self.ref_y * s),
            max(4, round(self.ref_width * s)),
            max(10, round(self.ref_height * s))
        )
        pygame.draw.rect(screen, color, screen_rect)


class Ball:
    def __init__(self):
        self.ref_size = 14.0
        self.ref_x = 0.0
        self.ref_y = 0.0
        self.vx = 0.0
        self.vy = 0.0
        self.speed = 6.0
        self.reset(layout["ref_w"])

    @property
    def rect(self):
        return pygame.Rect(
            round(self.ref_x),
            round(self.ref_y),
            round(self.ref_size),
            round(self.ref_size)
        )

    def reset(self, ref_w, direction=None, variant="Classic"):
        self.ref_y = (REF_HEIGHT - self.ref_size) / 2
        width_factor = min(1.35, max(1.0, (ref_w / 800.0) ** 0.35))
        self.speed = 6.0 * width_factor

        if variant in ("Squash", "Pelota / Practice"):
            self.ref_x = ref_w * 0.45
            direction = 1
        else:
            self.ref_x = (ref_w - self.ref_size) / 2
            if direction is None:
                direction = random.choice([-1, 1])

        angle = random.uniform(-math.pi / 4, math.pi / 4)
        self.vx = direction * self.speed * math.cos(angle)
        self.vy = self.speed * math.sin(angle)

    def bounce(self, paddle, direction_x, ref_w):
        ball_center = self.ref_y + self.ref_size / 2
        paddle_center = paddle.ref_y + paddle.ref_height / 2
        relative_y = (ball_center - paddle_center) / (paddle.ref_height / 2)
        relative_y = max(-1.0, min(1.0, relative_y))

        bounce_angle = relative_y * (math.pi / 3)
        max_speed = 14.0 * min(1.4, max(1.0, (ref_w / 800.0) ** 0.35))
        self.speed = min(max_speed, self.speed * 1.05)

        self.vx = direction_x * self.speed * math.cos(bounce_angle)
        self.vy = self.speed * math.sin(bounce_angle)

    def draw(self, lay):
        s = lay["scale"]
        size = max(6, round(self.ref_size * s))
        screen_rect = pygame.Rect(
            lay["field_x"] + round(self.ref_x * s),
            lay["field_y"] + round(self.ref_y * s),
            size,
            size
        )
        pygame.draw.rect(screen, WHITE, screen_rect)


def draw_side_borders(lay):
    if lay["field_x"] > 0:
        pygame.draw.line(screen, DARK_GRAY, (lay["field_x"], 0), (lay["field_x"], lay["win_h"]), 2)
        pygame.draw.line(screen, DARK_GRAY, (lay["field_x"] + lay["field_w"], 0), (lay["field_x"] + lay["field_w"], lay["win_h"]), 2)


def draw_center_line(lay):
    s = lay["scale"]
    dash_width = max(2, round(4 * s))
    dash_height = max(8, round(15 * s))
    step = max(16, round(30 * s))
    center_x = lay["field_x"] + lay["field_w"] // 2 - dash_width // 2

    for y in range(lay["field_y"], lay["field_y"] + lay["field_h"], step):
        pygame.draw.rect(screen, WHITE, (center_x, y, dash_width, dash_height))


def get_walls_for_variant(variant, ref_w):
    walls = []
    thickness = 14.0

    if variant in ("Squash", "Pelota / Practice"):
        walls.append(pygame.Rect(round(ref_w - thickness), 0, round(thickness), round(REF_HEIGHT)))

    elif variant == "Soccer (Hockey)":
        goal_opening = 180.0
        wall_h = (REF_HEIGHT - goal_opening) / 2.0
        walls.append(pygame.Rect(0, 0, round(thickness), round(wall_h)))
        walls.append(pygame.Rect(0, round(REF_HEIGHT - wall_h), round(thickness), round(wall_h)))
        walls.append(pygame.Rect(round(ref_w - thickness), 0, round(thickness), round(wall_h)))
        walls.append(pygame.Rect(round(ref_w - thickness), round(REF_HEIGHT - wall_h), round(thickness), round(wall_h)))

    elif variant == "Basketball":
        hoop_top = 140.0
        hoop_bottom = 265.0
        walls.append(pygame.Rect(0, 0, round(thickness), round(hoop_top)))
        walls.append(pygame.Rect(0, round(hoop_bottom), round(thickness), round(REF_HEIGHT - hoop_bottom)))
        walls.append(pygame.Rect(round(ref_w - thickness), 0, round(thickness), round(hoop_top)))
        walls.append(pygame.Rect(round(ref_w - thickness), round(hoop_bottom), round(thickness), round(REF_HEIGHT - hoop_bottom)))

    return walls


def draw_walls_and_goals(variant, lay):
    s = lay["scale"]
    ref_w = lay["ref_w"]
    walls = get_walls_for_variant(variant, ref_w)

    for w in walls:
        r = pygame.Rect(
            lay["field_x"] + round(w.x * s),
            lay["field_y"] + round(w.y * s),
            max(4, round(w.width * s)),
            max(4, round(w.height * s))
        )
        pygame.draw.rect(screen, WHITE, r)

    if variant == "Basketball":
        rim_w = max(8, round(24 * s))
        rim_h = max(3, round(5 * s))
        y1 = lay["field_y"] + round(140 * s)
        y2 = lay["field_y"] + round(265 * s)
        pygame.draw.rect(screen, YELLOW_ACCENT, (lay["field_x"] + round(14 * s), y1, rim_w, rim_h))
        pygame.draw.rect(screen, YELLOW_ACCENT, (lay["field_x"] + round(14 * s), y2 - rim_h, rim_w, rim_h))
        pygame.draw.rect(screen, YELLOW_ACCENT, (lay["field_x"] + lay["field_w"] - round(14 * s) - rim_w, y1, rim_w, rim_h))
        pygame.draw.rect(screen, YELLOW_ACCENT, (lay["field_x"] + lay["field_w"] - round(14 * s) - rim_w, y2 - rim_h, rim_w, rim_h))


def create_paddles_for_variant(variant, ref_w):
    if variant == "Classic":
        left = [Paddle(30, REF_HEIGHT // 2 - 45, 90, 0, REF_HEIGHT, side="left", edge_margin=30, owner=1)]
        right = [Paddle(ref_w - 30 - 12, REF_HEIGHT // 2 - 45, 90, 0, REF_HEIGHT, side="right", edge_margin=30, owner=2)]

    elif variant == "Pong Doubles":
        left = [
            Paddle(30, REF_HEIGHT // 4 - 30, 60, 0, REF_HEIGHT // 2, side="left", edge_margin=30, owner=1),
            Paddle(30, 3 * REF_HEIGHT // 4 - 30, 60, REF_HEIGHT // 2, REF_HEIGHT, side="left", edge_margin=30, owner=1)
        ]
        right = [
            Paddle(ref_w - 30 - 12, REF_HEIGHT // 4 - 30, 60, 0, REF_HEIGHT // 2, side="right", edge_margin=30, owner=2),
            Paddle(ref_w - 30 - 12, 3 * REF_HEIGHT // 4 - 30, 60, REF_HEIGHT // 2, REF_HEIGHT, side="right", edge_margin=30, owner=2)
        ]

    elif variant == "Super Pong":
        factor = 0.275
        left = [
            Paddle(30, REF_HEIGHT // 2 - 35, 70, 0, REF_HEIGHT, side="left", edge_margin=30, owner=1),
            Paddle(ref_w * factor, REF_HEIGHT // 2 - 35, 70, 0, REF_HEIGHT, side="left", midfield_factor=factor, owner=1)
        ]
        right = [
            Paddle(ref_w - 30 - 12, REF_HEIGHT // 2 - 35, 70, 0, REF_HEIGHT, side="right", edge_margin=30, owner=2),
            Paddle(ref_w * (1.0 - factor) - 12, REF_HEIGHT // 2 - 35, 70, 0, REF_HEIGHT, side="right", midfield_factor=factor, owner=2)
        ]

    elif variant == "Squash":
        left = [
            Paddle(30, REF_HEIGHT // 2 - 45, 85, 0, REF_HEIGHT, side="left", edge_margin=30, owner=1),
            Paddle(58, REF_HEIGHT // 2 - 45, 85, 0, REF_HEIGHT, side="left", edge_margin=58, owner=2)
        ]
        right = []

    elif variant == "Pelota / Practice":
        left = [Paddle(30, REF_HEIGHT // 2 - 45, 95, 0, REF_HEIGHT, side="left", edge_margin=30, owner=1)]
        right = []

    elif variant == "Soccer (Hockey)":
        striker_factor = 0.65
        left = [
            Paddle(32, REF_HEIGHT // 2 - 35, 70, 0, REF_HEIGHT, side="left", edge_margin=32, owner=1),
            Paddle(ref_w * striker_factor, REF_HEIGHT // 2 - 35, 70, 0, REF_HEIGHT, side="left", midfield_factor=striker_factor, owner=1)
        ]
        right = [
            Paddle(ref_w - 32 - 12, REF_HEIGHT // 2 - 35, 70, 0, REF_HEIGHT, side="right", edge_margin=32, owner=2),
            Paddle(ref_w * (1.0 - striker_factor) - 12, REF_HEIGHT // 2 - 35, 70, 0, REF_HEIGHT, side="right", midfield_factor=striker_factor, owner=2)
        ]

    elif variant == "Basketball":
        left = [Paddle(45, REF_HEIGHT // 2 - 45, 90, 0, REF_HEIGHT, side="left", edge_margin=45, owner=1)]
        right = [Paddle(ref_w - 45 - 12, REF_HEIGHT // 2 - 45, 90, 0, REF_HEIGHT, side="right", edge_margin=45, owner=2)]

    return left, right


def update_display_and_layout(left_paddles, right_paddles, ball):
    global screen, layout, font_large, font_medium, font_small
    w, h = screen.get_size()
    old_ref_w = layout["ref_w"]
    layout = calculate_layout(w, h, wide_playfield)
    font_large, font_medium, font_small = load_fonts(layout["scale"])

    for p in left_paddles + right_paddles:
        p.adjust_x_to_width(layout["ref_w"])
    if old_ref_w > 0:
        ball.ref_x = (ball.ref_x / old_ref_w) * layout["ref_w"]


def toggle_fullscreen(left_paddles, right_paddles, ball):
    global screen, is_fullscreen
    is_fullscreen = not is_fullscreen
    if is_fullscreen:
        screen = pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
        pygame.mouse.set_visible(False)
    else:
        screen = pygame.display.set_mode((DEFAULT_WIDTH, DEFAULT_HEIGHT))
        pygame.mouse.set_visible(True)
    update_display_and_layout(left_paddles, right_paddles, ball)


def toggle_width(left_paddles, right_paddles, ball):
    global wide_playfield
    wide_playfield = not wide_playfield
    update_display_and_layout(left_paddles, right_paddles, ball)


def toggle_sound():
    global sound_on
    sound_on = not sound_on
    if sound_on:
        sound_paddle.play()


def main():
    mode_list = ["Player vs. Computer", "Player vs. Player"]
    variant_list = [
        "Classic",
        "Pong Doubles",
        "Super Pong",
        "Squash",
        "Pelota",
        "Soccer (Hockey)",
        "Basketball"
    ]
    control_list = ["Keyboard (W / S)", "Mouse Wheel (Paddle)"]
    cpu_levels = [("Easy", 4.0), ("Medium", 6.0), ("Hard", 8.0)]

    idx_mode = 0
    idx_variant = 0
    idx_control = 0
    idx_cpu = 1

    state = "MENU"
    left_paddles, right_paddles = [], []
    ball = Ball()
    score1, score2 = 0, 0
    squash_turn = 1

    while True:
        scroll_y = 0
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                sys.exit()

            if event.type == pygame.MOUSEWHEEL:
                scroll_y += event.y

            if event.type == pygame.KEYDOWN:
                if event.key in (pygame.K_f, pygame.K_F11):
                    toggle_fullscreen(left_paddles, right_paddles, ball)

                elif event.key == pygame.K_b:
                    toggle_width(left_paddles, right_paddles, ball)

                elif event.key == pygame.K_m:
                    toggle_sound()

                elif event.key == pygame.K_ESCAPE:
                    if state == "MENU":
                        pygame.quit()
                        sys.exit()
                    else:
                        state = "MENU"

                elif state == "MENU":
                    if event.key == pygame.K_1:
                        idx_mode = (idx_mode + 1) % len(mode_list)
                    elif event.key == pygame.K_2:
                        idx_variant = (idx_variant + 1) % len(variant_list)
                    elif event.key == pygame.K_3:
                        idx_control = (idx_control + 1) % len(control_list)
                    elif event.key == pygame.K_4:
                        idx_cpu = (idx_cpu + 1) % len(cpu_levels)
                    elif event.key == pygame.K_5:
                        toggle_fullscreen(left_paddles, right_paddles, ball)
                    elif event.key == pygame.K_6:
                        toggle_width(left_paddles, right_paddles, ball)
                    elif event.key == pygame.K_7:
                        toggle_sound()
                    elif event.key == pygame.K_e:
                        pygame.quit()
                        sys.exit()
                    elif event.key == pygame.K_SPACE:
                        score1, score2 = 0, 0
                        squash_turn = 1
                        sel_var = variant_list[idx_variant]
                        left_paddles, right_paddles = create_paddles_for_variant(sel_var, layout["ref_w"])
                        ball.reset(layout["ref_w"], variant=sel_var)
                        state = "PLAY"

                elif state == "GAME_OVER":
                    if event.key == pygame.K_SPACE:
                        score1, score2 = 0, 0
                        squash_turn = 1
                        sel_var = variant_list[idx_variant]
                        left_paddles, right_paddles = create_paddles_for_variant(sel_var, layout["ref_w"])
                        ball.reset(layout["ref_w"], variant=sel_var)
                        state = "PLAY"

        screen.fill(BLACK)
        s = layout["scale"]
        fx = layout["field_x"]
        fy = layout["field_y"]
        fw = layout["field_w"]
        ref_w = layout["ref_w"]

        # --- STATE: MAIN MENU ---
        if state == "MENU":
            draw_side_borders(layout)

            menu_width = min(fw, int(800 * s))
            menu_x = fx + (fw - menu_width) // 2

            title = font_large.render("PONG Tribute", True, WHITE)
            subtitle = font_small.render("..........................................", True, GRAY)
            screen.blit(title, (fx + fw // 2 - title.get_width() // 2, fy + int(25 * s)))
            screen.blit(subtitle, (fx + fw // 2 - subtitle.get_width() // 2, fy + int(82 * s)))

            cur_var = variant_list[idx_variant]
            if cur_var == "Pelota":
                display_mode = "Singleplayer"
            else:
                display_mode = mode_list[idx_mode]

            display_screen = "Fullscreen" if is_fullscreen else "Windowed (800x600)"
            display_aspect = "Widescreen (16:9)" if wide_playfield else "Classic TV (4:3)"
            display_sound = "On" if sound_on else "Off"

            entries = [
                f"[1] Mode:            {display_mode}",
                f"[2] Variant:         {cur_var}",
                f"[3] Controls P1:     {control_list[idx_control]}",
                f"[4] CPU Difficulty:  {cpu_levels[idx_cpu][0]}",
                f"[5] Screen [F]:      {display_screen}",
                f"[6] Playfield [B]:   {display_aspect}",
                f"[7] Sound [M]:       {display_sound}",
            ]

            for i, text in enumerate(entries):
                is_gray = (i == 0 and cur_var == "Pelota") or \
                          (i == 3 and (idx_mode == 1 or cur_var == "Pelota"))
                color = GRAY if is_gray else WHITE
                line = font_medium.render(text, True, color)
                screen.blit(line, (menu_x + int(60 * s), fy + int((132 + i * 37) * s)))

            descriptions = {
                "Classic": "The 1972 original: 1 paddle per side.",
                "Pong Doubles": "2 shorter paddles per side (synchronously linked).",
                "Super Pong": "2 paddles in tandem (goalie + midfield).",
                "Squash": "Both players on the left take turns hitting against the right wall.",
                "Pelota": "Singleplayer Squash: hit the wall to score points (up to 11).",
                "Soccer (Hockey)": "Goalie + striker per side with centered goal openings.",
                "Basketball": "Deflect the ball into the elevated opponent's hoop."
            }
            info = font_small.render(descriptions[cur_var], True, GRAY)
            screen.blit(info, (menu_x + int(60 * s), fy + int(415 * s)))
            
            start_hint = font_medium.render("[SPACE] Start Game   |   [ESC] Exit", True, WHITE)
            screen.blit(start_hint, (fx + fw // 2 - start_hint.get_width() // 2, fy + int(495 * s)))

        # --- STATE: ACTIVE GAME ---
        elif state == "PLAY":
            keys = pygame.key.get_pressed()
            current_variant = variant_list[idx_variant]
            cpu_speed = cpu_levels[idx_cpu][1]

            p1_paddles = [p for p in left_paddles + right_paddles if p.owner == 1]
            p2_paddles = [p for p in left_paddles + right_paddles if p.owner == 2]

            for p in p1_paddles:
                if idx_control == 0:
                    p.move_keyboard(keys[pygame.K_w], keys[pygame.K_s])
                else:
                    if scroll_y != 0:
                        p.add_wheel_impulse(scroll_y)
                    p.update_wheel()

            if p2_paddles:
                if idx_mode == 0:
                    ball_center_y = ball.ref_y + ball.ref_size / 2
                    if current_variant == "Pong Doubles":
                        if ball.vx > 0:
                            if ball_center_y < REF_HEIGHT / 2:
                                target_top = ball_center_y
                                target_bottom = target_top + REF_HEIGHT / 2
                            else:
                                target_bottom = ball_center_y
                                target_top = target_bottom - REF_HEIGHT / 2
                        else:
                            target_top = REF_HEIGHT / 4
                            target_bottom = 3 * REF_HEIGHT / 4
                        p2_paddles[0].move_computer_target(target_top, cpu_speed)
                        p2_paddles[1].move_computer_target(target_bottom, cpu_speed)

                    elif current_variant == "Squash":
                        if squash_turn == 2 and ball.vx < 0:
                            target_y = ball_center_y
                        else:
                            target_y = REF_HEIGHT * 0.25 if ball_center_y > REF_HEIGHT / 2 else REF_HEIGHT * 0.75
                        p2_paddles[0].move_computer_target(target_y, cpu_speed)

                    else:
                        target_y = ball_center_y if ball.vx > 0 else (REF_HEIGHT / 2)
                        for p in p2_paddles:
                            p.move_computer_target(target_y, cpu_speed)
                else:
                    for p in p2_paddles:
                        p.move_keyboard(keys[pygame.K_UP], keys[pygame.K_DOWN])

            ball.ref_x += ball.vx
            ball.ref_y += ball.vy

            if ball.ref_y <= 0:
                ball.ref_y = 0
                ball.vy *= -1
                sound_wall.play()
            elif ball.ref_y + ball.ref_size >= REF_HEIGHT:
                ball.ref_y = REF_HEIGHT - ball.ref_size
                ball.vy *= -1
                sound_wall.play()

            ball_rect = ball.rect
            for wall in get_walls_for_variant(current_variant, ref_w):
                if ball_rect.colliderect(wall):
                    if wall.centerx > ref_w / 2 and ball.vx > 0:
                        ball.ref_x = wall.left - ball.ref_size
                        ball.vx *= -1
                        sound_wall.play()
                        if current_variant == "Pelota":
                            score1 += 1
                    elif wall.centerx <= ref_w / 2 and ball.vx < 0:
                        ball.ref_x = wall.right
                        ball.vx *= -1
                        sound_wall.play()
                    ball_rect = ball.rect
                    break

            if current_variant == "Squash":
                if ball.vx < 0:
                    active_paddle = p1_paddles[0] if squash_turn == 1 else p2_paddles[0]
                    if ball_rect.colliderect(active_paddle.rect):
                        ball.bounce(active_paddle, 1, ref_w)
                        sound_paddle.play()
                        squash_turn = 2 if squash_turn == 1 else 1
            else:
                for p in left_paddles:
                    if ball_rect.colliderect(p.rect) and ball.vx < 0:
                        ball.bounce(p, 1, ref_w)
                        sound_paddle.play()
                        break

                for p in right_paddles:
                    if ball_rect.colliderect(p.rect) and ball.vx > 0:
                        ball.bounce(p, -1, ref_w)
                        sound_paddle.play()
                        break

            if ball.ref_x + ball.ref_size < 0:
                if current_variant == "Squash":
                    if squash_turn == 1:
                        score2 += 1
                    else:
                        score1 += 1
                    sound_score.play()
                    squash_turn = 1
                    ball.reset(ref_w, variant=current_variant)
                elif current_variant == "Pelota":
                    sound_score.play()
                    ball.reset(ref_w, variant=current_variant)
                else:
                    score2 += 1
                    sound_score.play()
                    ball.reset(ref_w, direction=1, variant=current_variant)

            elif ball.ref_x > ref_w:
                score1 += 1
                sound_score.play()
                ball.reset(ref_w, direction=-1, variant=current_variant)

            if score1 >= WINNING_SCORE or score2 >= WINNING_SCORE:
                state = "GAME_OVER"

            draw_side_borders(layout)
            if current_variant not in ("Squash", "Pelota"):
                draw_center_line(layout)

            draw_walls_and_goals(current_variant, layout)

            if current_variant == "Pelota":
                text1 = font_large.render(f"HITS: {score1} / {WINNING_SCORE}", True, WHITE)
                screen.blit(text1, (fx + fw // 2 - text1.get_width() // 2, fy + int(25 * s)))
            else:
                text1 = font_large.render(str(score1), True, WHITE)
                text2 = font_large.render(str(score2), True, WHITE)
                screen.blit(text1, (fx + fw // 4 - text1.get_width() // 2, fy + int(30 * s)))
                screen.blit(text2, (fx + 3 * fw // 4 - text2.get_width() // 2, fy + int(30 * s)))

            if current_variant == "Squash":
                turn_name = "Player 1" if squash_turn == 1 else ("Computer" if idx_mode == 0 else "Player 2")
                turn_text = font_medium.render(f"TURN: {turn_name}", True, YELLOW_ACCENT)
                screen.blit(turn_text, (fx + fw // 2 - turn_text.get_width() // 2, fy + int(95 * s)))

            for p in left_paddles + right_paddles:
                color = WHITE
                if current_variant == "Squash":
                    color = YELLOW_ACCENT if p.owner == squash_turn else GRAY
                p.draw(layout, color)

            ball.draw(layout)

            sound_status = "On" if sound_on else "Off"
            esc_info = font_small.render(f"[ESC] Menu  |  [M] Sound: {sound_status}  |  [F] Fullscreen  |  [B] Width", True, GRAY)
            screen.blit(esc_info, (fx + int(12 * s), fy + layout["field_h"] - int(28 * s)))

        # --- STATE: GAME OVER (without center dashed line) ---
        elif state == "GAME_OVER":
            draw_side_borders(layout)
            current_variant = variant_list[idx_variant]

            if current_variant == "Pelota":
                end_text = font_medium.render(f"Complete! {score1} wall hits scored!", True, WHITE)
            else:
                winner = "Player 1" if score1 >= WINNING_SCORE else ("Computer" if idx_mode == 0 else "Player 2")
                end_text = font_medium.render(f"{winner} wins ({score1}:{score2})!", True, WHITE)

            restart_text = font_small.render("[SPACE] Play Again   |   [ESC] Main Menu", True, GRAY)

            screen.blit(end_text, (fx + fw // 2 - end_text.get_width() // 2, fy + layout["field_h"] // 2 - int(30 * s)))
            screen.blit(restart_text, (fx + fw // 2 - restart_text.get_width() // 2, fy + layout["field_h"] // 2 + int(20 * s)))

        pygame.display.flip()
        clock.tick(FPS)


if __name__ == "__main__":
    main()
