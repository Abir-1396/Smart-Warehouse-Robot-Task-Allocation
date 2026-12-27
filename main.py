"""Application entry point: python main.py"""
import pygame

from config import settings


def main(max_frames=None):
    """Open the window until it is closed (or max_frames is reached, for tests)."""
    pygame.init()
    screen = pygame.display.set_mode(settings.WINDOW_SIZE)
    pygame.display.set_caption(settings.WINDOW_TITLE)
    clock = pygame.time.Clock()
    font = pygame.font.Font(None, 36)
    text = font.render(settings.WINDOW_TITLE, True, (235, 235, 235))

    frames = 0
    running = True
    while running and (max_frames is None or frames < max_frames):
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
        screen.fill((30, 34, 42))
        screen.blit(text, text.get_rect(center=screen.get_rect().center))
        pygame.display.flip()
        clock.tick(settings.FPS)
        frames += 1

    pygame.quit()
    return frames


if __name__ == "__main__":
    main()
