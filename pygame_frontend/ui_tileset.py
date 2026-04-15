"""Tile atlas helper — loads a tileset image and blits individual tiles."""

import pygame

TILE_W = 16
TILE_H = 16


class Tileset:
    def __init__(self, path):
        self.image = pygame.image.load(path).convert()
        self.cols = self.image.get_width() // TILE_W
        self.rows = self.image.get_height() // TILE_H
        self.total = self.cols * self.rows

    def get_tile(self, index):
        """Return a 16x16 Surface for the given tile index."""
        if index < 0 or index >= self.total:
            index = 0
        col = index % self.cols
        row = index // self.cols
        rect = pygame.Rect(col * TILE_W, row * TILE_H, TILE_W, TILE_H)
        return self.image.subsurface(rect)

    def blit_tile(self, surface, index, dest_x, dest_y):
        """Blit tile at index onto surface at pixel position (dest_x, dest_y)."""
        tile = self.get_tile(index)
        surface.blit(tile, (dest_x, dest_y))
