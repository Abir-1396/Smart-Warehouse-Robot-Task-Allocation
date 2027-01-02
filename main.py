"""Application entry point: python main.py"""
import pygame

from config import settings
from visualization.ui import App


def main(max_frames=None):
    """Run the app until the window is closed (or max_frames is reached, for tests)."""
    pygame.init()
    screen = pygame.display.set_mode(settings.WINDOW_SIZE)
    pygame.display.set_caption(settings.WINDOW_TITLE)
    clock = pygame.time.Clock()
    app = App()

    frames = 0
    seconds = 0.0  # length of the previous frame, which drives the animation clock
    running = True
    while running and (max_frames is None or frames < max_frames):
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            else:
                app.handle_event(event)
        app.draw(screen)
        pygame.display.flip()
        app.update(seconds)  # after the flip, so "Running..." is visible while an algorithm works
        seconds = clock.tick(settings.FPS) / 1000
        frames += 1

    pygame.quit()
    return frames


if __name__ == "__main__":
    main()
