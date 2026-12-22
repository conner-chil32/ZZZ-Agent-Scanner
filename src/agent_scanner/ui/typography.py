"""Bundled typefaces for rendered cards."""
from functools import lru_cache

from PIL import ImageFont

from agent_scanner.paths import ASSETS

B='BarlowCondensed_700Bold'
M='DMMono_400Regular'
F='Montserrat_700Bold'

@lru_cache(100)
def font(f,size):
    return ImageFont.truetype(str(ASSETS/'fonts'/(f+'.ttf')),size)
