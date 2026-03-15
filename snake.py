import pygame
import random
import sys
import math

# ── Constants ────────────────────────────────────────────────────────────────
GRID        = 20
CELL        = 24
W           = GRID * CELL          # 480
HUD_H       = 36                   # top HUD bar height
SCREEN_W    = W
SCREEN_H    = W + HUD_H

FPS         = 60
INIT_SPEED  = 220   # ms per step (classic Nokia pace)

# Colours  (matching the HTML version exactly)
BG          = (  2,  8,  2)
GREEN       = (  0, 255, 65)
GREEN_DIM   = (  0, 204, 51)
GREEN_DARK  = (  0,  77, 20)
GREEN_FAINT = (  1,  26,  5)
AMBER       = (255, 170,  0)
RED         = (255,  34,  68)
HUD_BG      = (  5,  15,  5)
OVERLAY_BG  = ( 13,  13,  13)

# ── Helpers ──────────────────────────────────────────────────────────────────
def lerp_color(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))

def draw_glow_rect(surf, color, rect, blur=6):
    """Fake glow: draw progressively larger, dimmer rects underneath."""
    x, y, w, h = rect
    for i in range(blur, 0, -1):
        alpha = int(60 * (i / blur))
        s = pygame.Surface((w + i*2, h + i*2), pygame.SRCALPHA)
        s.fill((*color, alpha))
        surf.blit(s, (x - i, y - i))

# ── Game state ────────────────────────────────────────────────────────────────
class Snake:
    def __init__(self):
        self.reset()

    def reset(self):
        self.body     = [(10,10),(9,10),(8,10)]
        self.dir      = (1, 0)
        self.next_dir = (1, 0)
        self.score    = 0
        self.level    = 1
        self.speed    = INIT_SPEED
        self.alive    = True
        self.paused   = False
        self._last_step = pygame.time.get_ticks()
        self.food     = self._spawn_food()
        self._death_flash = 0   # flash counter when dying

    def _spawn_food(self):
        while True:
            pos = (random.randint(0, GRID-1), random.randint(0, GRID-1))
            if pos not in self.body:
                return pos

    def change_dir(self, d):
        # prevent 180° reversal
        if (d[0] != -self.dir[0]) or (d[1] != -self.dir[1]):
            self.next_dir = d

    def update(self, now):
        if not self.alive or self.paused:
            return
        if now - self._last_step < self.speed:
            return
        self._last_step = now

        self.dir = self.next_dir
        hx = self.body[0][0] + self.dir[0]
        hy = self.body[0][1] + self.dir[1]

        # Wall collision
        if not (0 <= hx < GRID and 0 <= hy < GRID):
            self.alive = False
            return
        # Self collision
        if (hx, hy) in self.body:
            self.alive = False
            return

        self.body.insert(0, (hx, hy))

        if (hx, hy) == self.food:
            self.score += self.level * 10
            # Level up every 5 eats worth of points
            threshold = self.level * 5 * self.level * 10
            if self.score > 0 and self.score % threshold == 0 and self.level < 9:
                self.level = min(self.level + 1, 9)
                self.speed = max(80, INIT_SPEED - (self.level - 1) * 18)
            self.food = self._spawn_food()
        else:
            self.body.pop()

# ── Renderer ──────────────────────────────────────────────────────────────────
class Renderer:
    def __init__(self, screen, font_small, font_med, font_big):
        self.screen     = screen
        self.font_small = font_small
        self.font_med   = font_med
        self.font_big   = font_big
        self._scanlines = self._build_scanlines()

    def _build_scanlines(self):
        """Pre-render a scanline overlay surface."""
        s = pygame.Surface((SCREEN_W, SCREEN_H), pygame.SRCALPHA)
        for y in range(0, SCREEN_H, 4):
            pygame.draw.line(s, (0, 0, 0, 18), (0, y), (SCREEN_W, y))
        return s

    def draw_hud(self, snake, best):
        pygame.draw.rect(self.screen, HUD_BG, (0, 0, SCREEN_W, HUD_H))
        pygame.draw.line(self.screen, GREEN_DARK, (0, HUD_H-1), (SCREEN_W, HUD_H-1))

        labels = [
            (f"SCORE  {snake.score}", 10),
            (f"SNAKE", SCREEN_W // 2),
            (f"BEST  {best}", SCREEN_W - 10),
        ]
        anchors = ["left", "center", "right"]
        for (text, x), anchor in zip(labels, anchors):
            surf = self.font_small.render(text, True, GREEN)
            r = surf.get_rect()
            r.centery = HUD_H // 2
            if anchor == "left":   r.left   = x
            elif anchor == "center": r.centerx = x
            else:                  r.right  = x
            self.screen.blit(surf, r)

        # Level indicator (right of SCORE)
        lvl = self.font_small.render(f"LVL {snake.level}", True, GREEN_DIM)
        self.screen.blit(lvl, lvl.get_rect(left=10, top=HUD_H // 2 + 2))

    def draw_grid(self):
        self.screen.fill(BG, (0, HUD_H, SCREEN_W, W))
        for gx in range(GRID):
            for gy in range(GRID):
                px = gx * CELL + CELL // 2 - 1
                py = HUD_H + gy * CELL + CELL // 2 - 1
                self.screen.set_at((px, py), GREEN_FAINT)

    def draw_food(self, food, t):
        pulse = 0.8 + 0.2 * math.sin(t * 8)
        fx = food[0] * CELL + CELL // 2
        fy = HUD_H + food[1] * CELL + CELL // 2
        r  = int(CELL * 0.28 * pulse)
        # Glow layers
        for i in range(5, 0, -1):
            alpha = int(40 * (i / 5))
            s = pygame.Surface((r*2 + i*4, r*2 + i*4), pygame.SRCALPHA)
            pygame.draw.circle(s, (*AMBER, alpha), (r + i*2, r + i*2), r + i*2)
            self.screen.blit(s, (fx - r - i*2, fy - r - i*2))
        pygame.draw.circle(self.screen, AMBER, (fx, fy), r)

    def draw_snake(self, body):
        for i, (gx, gy) in enumerate(body):
            is_head = (i == 0)
            pad     = 2 if is_head else 3
            alpha   = max(89, 255 - i * 5)
            color   = lerp_color(GREEN, GREEN_DIM, min(1.0, i * 0.04))
            rect    = (gx*CELL + pad, HUD_H + gy*CELL + pad, CELL - pad*2, CELL - pad*2)

            # Glow behind each segment
            blur = 5 if is_head else 2
            draw_glow_rect(self.screen, color, rect, blur)

            # Segment fill
            s = pygame.Surface((rect[2], rect[3]), pygame.SRCALPHA)
            s.fill((*color, alpha))
            self.screen.blit(s, (rect[0], rect[1]))

            # Head highlight
            if is_head:
                hw = rect[2]
                hh = int(rect[3] * 0.4)
                hs = pygame.Surface((hw, hh), pygame.SRCALPHA)
                hs.fill((255, 255, 255, 46))
                self.screen.blit(hs, (rect[0], rect[1]))

    def draw_dead_snake(self, body, lit):
        color = RED if lit else (51, 0, 16)
        for gx, gy in body:
            pygame.draw.rect(self.screen, color,
                             (gx*CELL+2, HUD_H + gy*CELL+2, CELL-4, CELL-4))

    def draw_overlay(self, title, subtitle, hint, title_color=GREEN):
        # Semi-transparent cover
        ov = pygame.Surface((SCREEN_W, W), pygame.SRCALPHA)
        ov.fill((13, 13, 13, 220))
        self.screen.blit(ov, (0, HUD_H))

        # Title
        t = self.font_big.render(title, True, title_color)
        self.screen.blit(t, t.get_rect(center=(SCREEN_W//2, HUD_H + W//2 - 40)))

        # Subtitle
        if subtitle:
            s = self.font_med.render(subtitle, True, GREEN_DIM)
            self.screen.blit(s, s.get_rect(center=(SCREEN_W//2, HUD_H + W//2 + 10)))

        # Hint (blinking)
        if hint and (pygame.time.get_ticks() // 500) % 2 == 0:
            h = self.font_small.render(hint, True, GREEN_DARK)
            self.screen.blit(h, h.get_rect(center=(SCREEN_W//2, HUD_H + W//2 + 48)))

    def apply_scanlines(self):
        self.screen.blit(self._scanlines, (0, 0))


# ── Main ──────────────────────────────────────────────────────────────────────
def main():
    pygame.init()
    screen = pygame.display.set_mode((SCREEN_W, SCREEN_H))
    pygame.display.set_caption("SNAKE")
    clock  = pygame.time.Clock()

    # Fonts — use monospace system font as fallback
    def get_font(size, bold=False):
        for name in ("Share Tech Mono", "Courier New", "Courier", "monospace"):
            try:
                f = pygame.font.SysFont(name, size, bold=bold)
                if f:
                    return f
            except Exception:
                pass
        return pygame.font.SysFont(None, size, bold=bold)

    font_small = get_font(13)
    font_med   = get_font(18)
    font_big   = get_font(36, bold=True)

    renderer = Renderer(screen, font_small, font_med, font_big)
    snake    = Snake()
    best     = 0

    STATE_IDLE    = "idle"
    STATE_PLAYING = "playing"
    STATE_DEAD    = "dead"
    state         = STATE_IDLE

    death_timer   = 0
    death_flashes = 0
    FLASH_TOTAL   = 6

    DIR_MAP = {
        pygame.K_UP:    (0,-1), pygame.K_w: (0,-1),
        pygame.K_DOWN:  (0, 1), pygame.K_s: (0, 1),
        pygame.K_LEFT:  (-1,0), pygame.K_a: (-1,0),
        pygame.K_RIGHT: ( 1,0), pygame.K_d: ( 1,0),
    }

    while True:
        now = pygame.time.get_ticks()
        t   = now / 1000.0

        # ── Events ────────────────────────────────────────────────────────────
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit(); sys.exit()

            if event.type == pygame.KEYDOWN:
                if event.key in (pygame.K_ESCAPE, pygame.K_q):
                    pygame.quit(); sys.exit()

                if state == STATE_PLAYING:
                    if event.key == pygame.K_p:
                        snake.paused = not snake.paused
                    elif event.key in DIR_MAP:
                        snake.change_dir(DIR_MAP[event.key])

                elif state in (STATE_IDLE, STATE_DEAD):
                    if event.key in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_KP_ENTER):
                        snake.reset()
                        state = STATE_PLAYING

        # ── Update ────────────────────────────────────────────────────────────
        if state == STATE_PLAYING:
            snake.update(now)
            if not snake.alive:
                state       = STATE_DEAD
                best        = max(best, snake.score)
                death_timer  = now
                death_flashes = 0

        # ── Draw ──────────────────────────────────────────────────────────────
        renderer.draw_hud(snake, best)
        renderer.draw_grid()

        if state == STATE_IDLE:
            renderer.draw_snake(snake.body)
            renderer.draw_overlay(
                "SNAKE", None,
                "PRESS ENTER TO START",
            )

        elif state == STATE_PLAYING:
            renderer.draw_food(snake.food, t)
            renderer.draw_snake(snake.body)
            if snake.paused:
                renderer.draw_overlay("PAUSED", None, "PRESS P TO RESUME")

        elif state == STATE_DEAD:
            elapsed = now - death_timer
            flash_n = elapsed // 120
            lit     = flash_n % 2 == 0

            if flash_n < FLASH_TOTAL:
                renderer.draw_dead_snake(snake.body, lit)
            else:
                renderer.draw_dead_snake(snake.body, False)
                renderer.draw_overlay(
                    "GAME OVER",
                    f"SCORE  {snake.score}",
                    "PRESS ENTER TO RETRY",
                    title_color=RED,
                )

        renderer.apply_scanlines()
        pygame.display.flip()
        clock.tick(FPS)


if __name__ == "__main__":
    main()
