import pygame
from collections import deque

# Three brush size options 
BRUSH_SIZES = [2, 5, 10]

# Flood fill using BFS — starts at 'start' pixel and fills all

def flood_fill(surface, start, fill_color):
    x0, y0 = start
    w, h = surface.get_size()

   
    if not (0 <= x0 < w and 0 <= y0 < h):
        return

    # remember the color we want to replace
    target_color = tuple(surface.get_at((x0, y0))[:3])
    new_color = tuple(fill_color[:3])

    # no work needed if the area is already the right color
    if target_color == new_color:
        return

    # 2D grid to track which pixels we already visited
    
    visited = [[False] * w for _ in range(h)]

    #BFS queue starts at the clicked pixel
    queue = deque()
    queue.append((x0, y0))
    visited[y0][x0] = True

    while queue:
        x, y = queue.popleft()

        #skip if this pixel changed color 
        if tuple(surface.get_at((x, y))[:3]) != target_color:
            continue

        #paint this pixel
        surface.set_at((x, y), new_color)

        #check neighbours
        for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if 0 <= nx < w and 0 <= ny < h and not visited[ny][nx]:
                visited[ny][nx] = True
                queue.append((nx, ny))